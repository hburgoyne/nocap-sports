"""Predict one game from a league's published ratings."""

import json
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

from nocap.engine import model
from nocap.catalog import (
    EASTERN, MODELS_DIR, NotCovered, current_season, get_card, load, primary, season_name, slug, start_time,
    winner_prediction,
)

# A scheduled job replaces these files each morning. See .github/workflows/daily.yml.
RATINGS = "https://raw.githubusercontent.com/hburgoyne/nocap-sports/ratings"
STALE = timedelta(hours=40)  # the daily job can start seven hours late
# Short names for places in the professional leagues, as ids.
PLACES = {
    "gb": "green-bay", "kc": "kansas-city", "la": "los-angeles", "lv": "las-vegas", "ne": "new-england",
    "no": "new-orleans", "ny": "new-york", "okc": "oklahoma-city", "philly": "philadelphia", "sa": "san-antonio",
    "sf": "san-francisco", "tb": "tampa-bay",
}
# Words that fit a team only by accident, such as "City" for Kansas City.
VAGUE = set("bay city east golden los new north of saint san south st state the west".split())


def matchup(home, away, day, neutral_site, ratings):
    """The home team's chance of winning, its 80% range, and the points behind them, for two team ids."""
    weights = load(MODELS_DIR / ratings["model"] / "weights.json")
    order = [team["id"] for team in ratings["teams"]]
    h, a = order.index(home), order.index(away)
    ours, theirs = ratings["teams"][h], ratings["teams"][a]
    edge = 0 if neutral_site else ours.get("home_edge", 0)
    legs = weights.get("tired", 0) * (_tired(theirs, day, ratings) - _tired(ours, day, ratings))
    news = weights.get("news", 1) * (ours.get("news", 0) - theirs.get("news", 0))
    gap = ours["rating"] - theirs["rating"] + edge + legs + news
    spread = ratings["covariance"]
    days = max((day - date.fromisoformat(ratings.get("uncertain_from", ratings["results_through"]))).days, 0)
    variance = spread[h][h] + spread[a][a] - 2 * spread[max(h, a)][min(h, a)]
    variance += 2 * weights["drift"] * days  # teams change between now and the game

    coefficients, noise = (weights["home"], weights["gap"]), weights["noise"]
    p = float(model.probability(coefficients, 0 if neutral_site else 1, gap, variance, noise)[0])
    if (day.month, day.day) >= (12, 14) or day.month == 1:  # who plays in a bowl is anyone's guess, which widens only the range
        variance += weights.get("bowls", 0)
    at_home = 0 if neutral_site else weights["home"] / weights["gap"]
    digits = weights.get("digits", 1)  # goals need more than points
    league = ratings["model"].split("-")[0]
    return p, model.range_around(league, p, coefficients, 0 if neutral_site else 1, gap, variance, noise), {
        "expected_home_margin": round(gap + at_home, digits),
        "home_advantage_points": round(at_home + edge, digits),
        **({"tired_legs_points": round(legs, digits)} if "tired" in weights else {}),
        **({"player_news_points": round(news, digits)} if "news" in weights or "news" in ours or "news" in theirs else {}),
        "team_ratings": {home: ours["rating"], away: theirs["rating"]},
        "typical_rating_error": round(variance**0.5, digits),
    }


def _tired(team, day, ratings):
    """Whether the team plays, or played, the day before."""
    before = (day - timedelta(days=1)).isoformat()
    return team.get("last_played") == before or any(
        team["id"] in (game["home"], game["away"]) and game["starts_at"].startswith(before)
        for game in ratings.get("upcoming", ())
    )


def estimate(*game):
    """Only the probability and its range."""
    return matchup(*game)[:2]


def locate(home, away, starts_at, now, ratings, names):
    """Settle which game this is: the home team, the away team, the start, its place on the schedule, and warnings.

    With no `starts_at`, it is the teams' next listed game, whichever is at home.
    If none is listed, it is a made-up game today, and a warning says so.
    """
    games = [(datetime.fromisoformat(game["starts_at"]), game) for game in ratings.get("upcoming", ())
             if {game["home"], game["away"]} == {home, away}]
    ahead = [(at, game) for at, game in games if not begun(at, game["time_set"], now)]
    playing = [at for at, game in games if begun(at, game["time_set"], now) and now - at < timedelta(hours=12)]
    teams = f"{names[home]} and {names[away]}"
    already = f"{teams} have already started their game. These models only predict games that have not started."

    if starts_at is None:
        if ahead:
            at, game = ahead[0]
            unset = [] if game["time_set"] else ["The start time is not set yet. Trust only the date."]
            if at <= now:
                unset = ["The start time is not set, so this game may have started already. Check before you use this."]
            return game["home"], game["away"], at.astimezone(EASTERN), game, unset
        if playing:
            raise NotCovered(already)
        return home, away, now.astimezone(EASTERN).replace(microsecond=0), None, [
            f"Not a real game: {teams} have no game listed in the next 7 days. This is what we would say if they "
            "played today. For a real game after that, give starts_at."
        ]

    start = start_time(starts_at, now)
    near = [(abs(at - start) if game["time_set"] else timedelta(0), i) for i, (at, game) in enumerate(ahead)
            if (abs(at - start) < timedelta(hours=18) if game["time_set"] else at.date() == start.date())]
    if near:
        apart, i = min(near)
        at, game = ahead[i]
        if apart <= timedelta(hours=1):
            return home, away, start, game, []
        return home, away, at.astimezone(EASTERN), game, [
            f"The schedule lists this game at {at:%Y-%m-%d %H:%M} Eastern, not the time you gave, so we used that."
        ]
    if any(abs(at - start) < timedelta(hours=18) for at in playing):
        raise NotCovered(already)
    if "updated_at" in ratings and start < datetime.fromisoformat(ratings["updated_at"]) + timedelta(days=7):
        following = f" Their next listed game is on {ahead[0][0]:%Y-%m-%d}." if ahead else ""
        return home, away, start, None, [f"This game is not on the schedule, so check that it exists.{following}"]
    return home, away, start, None, ["We have no schedule for this date, so check that the game exists."]


def begun(at, time_set, now):
    """Whether a listed game has started. One with no time yet is listed at midnight, so it counts until the day ends."""
    return (at if time_set else at + timedelta(days=1)) <= now


def freshness(ratings, now):
    """When the ratings were updated, in words, and a warning about anything that is missing or old."""
    if "updated_at" not in ratings:
        return f"Counts results through {ratings['results_through']}.", []
    updated = datetime.fromisoformat(ratings["updated_at"])
    text = f"Updated {updated:%Y-%m-%d %H:%M} UTC. The latest game counted was on {ratings['results_through']}."
    warnings = []
    if now - updated > STALE:
        warnings.append("The ratings missed their daily update, so recent games are not counted.")
    if missing := ratings.get("missing_results"):
        games = "1 game that should be over has" if missing == 1 else f"{missing} games that should be over have"
        warnings.append(f"Our data source may have stopped updating: {games} no result yet, so the ratings may be out of date.")
    if old := ratings.get("old_inputs"):
        listed = ", ".join(f"{name} (last updated {when})" for name, when in old.items())
        warnings.append(f"Some inputs could not be brought up to date: {listed}. Check recent news.")
    return text, warnings


class League:
    """One league's predictions.

    nicknames: other names for a team, and its id. A name that two teams share has both ids.
    places: short names for places, such as PLACES.
    unknown: what the model never knows, which every reply lists in `missing_inputs`.
    """

    def __init__(self, league, nicknames, kind, advice, places=(), unknown=()):
        self.id, self.nicknames, self.kind, self.advice = league, nicknames, kind, advice
        self.places, self.unknown = dict(places), unknown
        self.model = primary(league)
        self.url = f"{RATINGS}/{league}-ratings.json"
        self.saved, self.saved_at = None, 0.0

    def current_ratings(self):
        """The published ratings, downloaded at most once an hour."""
        if self.saved is None or time.monotonic() - self.saved_at > 3600:
            try:
                with urllib.request.urlopen(self.url, timeout=10) as response:
                    self.saved, self.saved_at = json.load(response), time.monotonic()
            except OSError as error:
                if self.saved is None:
                    raise ValueError("Today's ratings could not be downloaded. Try again soon.") from error
        return self.saved

    def find_team(self, query, names):
        """The id of a team. A name that could be two teams is an error, not a guess."""
        team = re.sub(r"-st$", "-state", slug(query)).replace("-and-", "-")
        team = re.sub("^university-of-", "", team) if team not in names else team
        team = self.nicknames.get(team, team)
        if isinstance(team, str) and team not in names:
            team = "-".join(self.places.get(word, word) for word in team.split("-"))
            team = self.nicknames.get(team, team)
        if not isinstance(team, str):
            raise NotCovered(f"{query!r} could be {' or '.join(names[t] for t in team)}. {self.advice}")
        for choice in (team, re.sub("^st-", "saint-", team), re.sub("^saint-", "st-", team)):
            if choice in names:
                return choice
        asked = set(team.split("-"))
        close = [t for t in names if asked <= set(t.split("-"))] if asked - VAGUE else []
        if len(close) == 1:
            return close[0]
        close = close or [t for t in names if t.split("-")[0] == team.split("-")[0]]
        hint = f" Did you mean: {', '.join(names[t] for t in close)}?" if close else ""
        raise NotCovered(f"No single {self.kind} matches {query!r}. {self.advice}{hint}")

    def predict_game(self, home, away, starts_at=None, neutral_site=None, now=None, ratings=None, prepare=None):
        """Return a prediction in the shared format (public/schema/prediction.schema.json).

        With no `starts_at`, it predicts the teams' next scheduled game and takes the
        home team and site from the schedule. `ratings` replaces the published
        ratings, for tests and for your own versions. `prepare` may change them once
        the start is known.
        """
        card = get_card(self.model)
        now = now or datetime.now(timezone.utc)
        ratings = ratings or self.current_ratings()
        names = {team["id"]: team["name"] for team in ratings["teams"]}
        home, away = self.find_team(home, names), self.find_team(away, names)
        if home == away:
            raise ValueError("Home and away must be different teams.")

        updated, warnings = freshness(ratings, now)
        home, away, start, game, notes = locate(home, away, starts_at, now, ratings, names)
        warnings += notes
        if starts_at is None and game:
            neutral_site = game["neutral_site"]
        if current_season(self.id, start) != ratings["season"]:
            raise NotCovered(
                f"Ratings cover the {season_name(self.id, ratings['season'])} season, with results through {ratings['results_through']}."
            )
        listed = game is not None
        if listed and neutral_site is None:
            neutral_site = game["neutral_site"]
        neutral_site = bool(neutral_site)
        if listed and (neutral_site != game["neutral_site"] or (home != game["home"] and not neutral_site)):
            where = "a neutral site" if game["neutral_site"] else f"{names[game['home']]}'s home"
            warnings.append(f"The schedule lists this game at {where}. Check the site, or leave out starts_at to use the schedule.")

        ratings = prepare(ratings, start) if prepare else ratings
        p, spread, details = matchup(home, away, start.date(), neutral_site, ratings)
        return winner_prediction(
            card, self.id, start, now, (home, names[home]), (away, names[away]), p, spread,
            {"neutral_site": neutral_site, "on_schedule": listed, "ratings": updated}, list(self.unknown), warnings, details,
        )
