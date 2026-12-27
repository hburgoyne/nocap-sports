"""Predict one game from today's published ratings."""

import json
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

from nocap.catalog import MODELS_DIR, NotCovered, get_card, load, primary, slug, start_time, winner_prediction
from nocap.cbb import model
from nocap.stats import range80

# A scheduled job replaces this file each morning. See .github/workflows/college.yml.
RATINGS_URL = "https://raw.githubusercontent.com/hburgoyne/nocap-sports/ratings/cbb-ratings.json"
DEFAULT = primary("cbb")
STALE = timedelta(hours=40)  # the daily job can start seven hours late
# Other names for a school, as ids.
NICKNAMES = {
    "albany": "ualbany", "appalachian-state": "app-state", "california-state-long-beach": "long-beach-state",
    "central-florida": "ucf", "connecticut": "uconn", "louisiana-state": "lsu", "miami-fl": "miami",
    "miami-florida": "miami", "miami-ohio": "miami-oh", "mississippi": "ole-miss",
    "north-carolina-state": "nc-state", "penn": "pennsylvania", "pitt": "pittsburgh",
    "southern-california": "usc", "southern-methodist": "smu", "umass": "massachusetts",
    "unc": "north-carolina", "usc-upstate": "south-carolina-upstate",
}
_saved = {"at": 0.0, "ratings": None}


def current_ratings():
    """The published ratings, downloaded at most once an hour."""
    if time.monotonic() - _saved["at"] > 3600 or _saved["ratings"] is None:
        try:
            with urllib.request.urlopen(RATINGS_URL, timeout=10) as response:
                _saved.update(at=time.monotonic(), ratings=json.load(response))
        except OSError as error:
            if _saved["ratings"] is None:
                raise ValueError("Today's ratings could not be downloaded. Try again soon.") from error
    return _saved["ratings"]


def _find_team(query, names):
    """The id of a school. A name that could be two schools is an error, not a guess."""
    team = re.sub(r"-st$", "-state", slug(query)).replace("-and-", "-")
    team = NICKNAMES.get(team, team)
    for choice in (team, re.sub("^st-", "saint-", team), re.sub("^saint-", "st-", team)):
        if choice in names:
            return choice
    asked = set(team.split("-"))
    close = [t for t in names if asked <= set(t.split("-"))]
    if len(close) == 1:
        return close[0]
    close = close or [t for t in names if t.split("-")[0] == team.split("-")[0]]
    hint = f" Did you mean: {', '.join(names[t] for t in close)}?" if close else ""
    raise NotCovered(
        f"No single Division I men's team matches {query!r}. Use the school's name without its nickname.{hint}"
    )


def matchup(home, away, day, neutral_site, ratings):
    """The home team's chance of winning, its 80% range, and the points behind them, for two team ids."""
    weights = load(MODELS_DIR / ratings.get("model", DEFAULT) / "weights.json")
    order = [team["id"] for team in ratings["teams"]]
    h, a = order.index(home), order.index(away)
    ours, theirs = ratings["teams"][h], ratings["teams"][a]
    edge = 0 if neutral_site else ours.get("home_edge", 0)
    gap = ours["rating"] - theirs["rating"] + edge
    spread = ratings["covariance"]
    days = max((day - date.fromisoformat(ratings["results_through"])).days, 0)
    variance = spread[h][h] + spread[a][a] - 2 * spread[max(h, a)][min(h, a)]
    variance += 2 * weights["drift"] * days  # teams change between now and the game

    coefficients, noise = (weights["home"], weights["gap"]), weights["noise"]
    p = float(model.probability(coefficients, 0 if neutral_site else 1, gap, variance, noise)[0])
    at_home = 0 if neutral_site else weights["home"] / weights["gap"]
    return p, range80(p, variance * model.slope(coefficients, noise) ** 2), {
        "expected_home_margin": round(gap + at_home, 1),
        "home_court_points": round(at_home + edge, 1),
        "team_ratings": {home: ours["rating"], away: theirs["rating"]},
        "typical_rating_error": round(variance**0.5, 1),
    }


def estimate(*game):
    """Only the probability and its range."""
    return matchup(*game)[:2]


def _scheduled(home, away, now, ratings):
    """The two teams' next listed game, whichever is at home."""
    for game in ratings.get("upcoming", ()):
        if {game["home"], game["away"]} == {home, away} and datetime.fromisoformat(game["starts_at"]) > now:
            return game
    return None


def _freshness(ratings, now):
    """When the ratings were updated, in words, and a warning if that was too long ago."""
    if "updated_at" not in ratings:
        return f"Counts results through {ratings['results_through']}.", []
    updated = datetime.fromisoformat(ratings["updated_at"])
    text = f"Updated {updated:%Y-%m-%d %H:%M} UTC with every result available. The latest game counted was on {ratings['results_through']}."
    late = now - updated > STALE
    return text, ["The ratings missed their daily update, so recent games are not counted."] if late else []


def predict_game(home, away, starts_at=None, neutral_site=None, now=None, ratings=None):
    """Return a prediction in the shared format (public/schema/prediction.schema.json).

    With no `starts_at`, it predicts the teams' next scheduled game and takes the
    home team and site from the schedule. `ratings` replaces the published
    ratings, for tests and for your own versions.
    """
    card = get_card(DEFAULT)
    now = now or datetime.now(timezone.utc)
    ratings = ratings or current_ratings()
    names = {team["id"]: team["name"] for team in ratings["teams"]}
    home, away = _find_team(home, names), _find_team(away, names)
    if home == away:
        raise ValueError("Home and away must be different teams.")

    freshness, warnings = _freshness(ratings, now)
    game = _scheduled(home, away, now, ratings)
    if starts_at is None:
        if game is None:
            raise NotCovered(
                f"{names[home]} and {names[away]} have no game scheduled in the next 7 days. "
                "For a later game, or one that is not scheduled, give starts_at."
            )
        home, away, starts_at = game["home"], game["away"], game["starts_at"]
        neutral_site = game["neutral_site"]
        if not game["time_set"]:
            warnings.append("The start time is not set yet. Trust only the date.")
    start = start_time(starts_at, now)
    if start.year + (start.month >= 7) != ratings["season"]:
        raise NotCovered(
            f"Ratings cover the season ending in {ratings['season']}, with results through {ratings['results_through']}."
        )
    listed = game is not None and abs(datetime.fromisoformat(game["starts_at"]) - start) < timedelta(hours=18)
    if listed and neutral_site is None:
        neutral_site = game["neutral_site"]
    neutral_site = bool(neutral_site)
    if listed and (neutral_site != game["neutral_site"] or (home != game["home"] and not neutral_site)):
        where = "a neutral site" if game["neutral_site"] else f"{names[game['home']]}'s home court"
        warnings.append(f"The schedule lists this game at {where}. Check the site, or leave out starts_at to use the schedule.")

    p, spread, details = matchup(home, away, start.date(), neutral_site, ratings)
    return winner_prediction(
        card, "cbb", start, now, (home, names[home]), (away, names[away]), p, spread,
        {"neutral_site": neutral_site, "on_schedule": listed, "ratings": freshness}, [], warnings, details,
    )
