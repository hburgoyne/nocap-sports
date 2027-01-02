"""Predict one tennis match from today's published ratings. It runs on the hosted server, so it must not need pandas."""

import json
import math
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

from nocap.catalog import EASTERN, MODELS_DIR, NotCovered, find, get_card, load, start_time, winner_prediction
from nocap.engine.predictor import RATINGS, freshness
from nocap.stats import expit, range80
from nocap.tennis.models import TOURS, SETTINGS, model
from nocap.tennis.ratings import SURFACES, Ratings

DAY_ONE = date(2000, 1, 1)
ZONE = timezone.utc  # match dates in our data are in universal time, so the day of a prediction is too. The live record uses this as well
RUSTY = 90  # days without a match before we warn
HINT = "We rate players who had a tour match in the past two years. Check the spelling, or give the full name."
STEEP = math.pi / 3**0.5  # how steeply the chance rises with the gap in typical misses, if luck follows the logistic curve
_saved = {}


def current_ratings(tour):
    """The published ratings, downloaded at most once an hour."""
    ratings, when = _saved.get(tour, (None, 0.0))
    if ratings is None or time.monotonic() - when > 3600:
        try:
            with urllib.request.urlopen(f"{RATINGS}/{tour}-ratings.json", timeout=10) as response:
                _saved[tour] = ratings, _ = json.load(response), time.monotonic()
        except OSError as error:
            if ratings is None:
                raise ValueError("Today's ratings could not be downloaded. Try again soon.") from error
    return ratings


def chance(gap, variance, five, settings, weights):
    """The chance of winning and its 80% range, from the gap between two players and the variance of our error about it.

    The chance is an average over that error, which pulls it toward 50%: hence the variance under the
    root. The fitted weights carry more of that pull, so the range must not use them: it turns points
    into log-odds with STEEP. Had we underrated every variance by one factor, luck included, as for the
    women (`WIDER` in models.py), that factor would cancel here. experiments/tennis_ranges.py
    checks the range against invented matches with known chances.
    """
    p = expit((weights["gap"] + weights["five"] * five) * gap / (settings.noise + variance) ** 0.5)
    return p, range80(p, variance * steepness(five, settings) ** 2)


def steepness(five, settings, variance=0.0):
    """How much one point of true gap moves the log-odds, on average over an error of this variance. In five sets, luck counts for less."""
    return STEEP / (settings.noise * (1 - five * (1 - settings.five)) + variance) ** 0.5


def rating_gap(a, b, day, surface, ratings):
    """How many points better player a is than b, the variance of our error about that, and each player's level, for two player ids."""
    settings = SETTINGS[ratings["league"]]
    players = {player["id"]: player for player in ratings["players"] if player["id"] in (a, b)}
    state = Ratings(settings)
    for player, about in players.items():
        if about["last_match"] is None:
            continue  # a newcomer
        state.load(player, about["levels"], about["covariance"], (date.fromisoformat(about["last_match"]) - DAY_ONE).days)
    today = max((day - DAY_ONE).days, *(state.seen.get(player, 0) for player in (a, b)))
    return *state.compare(a, b, today, surface), {player: state.on(player, today, surface) for player in (a, b)}


def matchup(a, b, day, surface, five, ratings):
    """Player a's chance of winning, its 80% range, and the points behind them, for two player ids."""
    tour = ratings["league"]
    weights = load(MODELS_DIR / model(tour) / "weights.json")
    gap, variance, levels = rating_gap(a, b, day, surface, ratings)
    p, spread = chance(gap, variance, five, SETTINGS[tour], weights)
    return float(p), spread, {
        "rating_gap": round(gap, 1),
        "ratings": {player: round(level, 1) for player, level in levels.items()},
        "typical_rating_error": round((variance * weights["wider"]) ** 0.5, 1),
    }


def estimate(a, b, day, _, ratings):
    """What the live record saves: the probability and range of a listed match, on its own surface."""
    match = next((m for m in ratings["upcoming"] if {m["a"], m["b"]} == {a, b}), None)
    if match is None:
        raise ValueError("The ratings do not list this match.")
    return matchup(a, b, day, match["surface"], match["best_of"] == 5, ratings)[:2]


def find_players(player_a, player_b, tour, every):
    """The tour both play on, and their ids. Every name must fit one player, and both must play on the same tour."""
    found, problems = {}, []
    for name, ratings in every.items():
        names = {player["id"]: player["name"] for player in ratings["players"]}
        try:
            found[name] = [find(player, names, f"{TOURS[name]} player", HINT) for player in (player_a, player_b)]
        except ValueError as error:
            problems.append(error)
    if len(found) > 1:
        raise ValueError(f"Both names fit players on both tours. Say which tour: {' or '.join(found)}.")
    if found:
        return next(iter(found.items()))
    unclear = [error for error in problems if not isinstance(error, NotCovered)]
    if unclear:
        raise unclear[0]
    if len(every) == 1:
        raise problems[0]
    for player in (player_a, player_b):
        names = {(name, p["id"]): p["name"] for name, ratings in every.items() for p in ratings["players"]}
        find(player, names, "ATP or WTA player", HINT)  # says which of the two we do not know
    raise NotCovered(f"{player_a!r} and {player_b!r} are not on the same tour. We only rate singles matches between two men or two women.")


def predict_match(player_a, player_b, starts_at=None, surface=None, best_of=None, tour=None, now=None, ratings=None):
    """Return a prediction in the shared format (public/schema/prediction.schema.json).

    With no `starts_at`, it predicts their next listed match, and takes the surface and
    length from the schedule. `ratings` replaces the published ones, for tests: {tour: ratings}.
    """
    now = now or datetime.now(timezone.utc)
    if tour is not None and (tour := tour.lower()) not in TOURS:
        raise ValueError(f"tour must be {' or '.join(TOURS)}.")
    if surface is not None and (surface := surface.lower()) not in SURFACES:
        raise ValueError(f"surface must be one of: {', '.join(SURFACES)}.")
    if best_of not in (None, 3, 5):
        raise ValueError("best_of must be 3 or 5.")
    every = {name: (ratings or {}).get(name) or current_ratings(name) for name in ([tour] if tour else TOURS)}
    tour, (a, b) = find_players(player_a, player_b, tour, every)
    if a == b:
        raise ValueError("Give two different players.")
    ratings = every[tour]
    names = {player["id"]: player["name"] for player in ratings["players"]}
    updated, warnings = freshness(ratings, now)

    match, start, notes = locate(a, b, starts_at, now, ratings, f"{names[a]} and {names[b]}")
    warnings += notes
    listed = match is not None
    if listed:
        for given, kind in ((surface, "surface"), (best_of, "best_of")):
            if given is not None and match[kind] is not None and given != match[kind]:
                warnings.append(f"The schedule says {kind} is {match[kind]}, not {given}. We used what you gave.")
        surface, best_of = surface or match["surface"], best_of or match["best_of"]
    if surface is None:
        warnings.append("We do not know the surface, so this ignores how each player does on it. Give surface for a better answer.")
    if best_of is None:
        best_of = 3
        if tour == "atp":
            warnings.append("This assumes best of three sets. Men's matches in the main draw of a Grand Slam are best of five: for those, set best_of to 5.")
    day = start.astimezone(ZONE).date()
    for player in ratings["players"]:
        if player["id"] in (a, b) and player["last_match"] is None:
            warnings.append(f"{player['name']} has no completed tour match in the past two years, so we treat them as a newcomer. That is mostly a guess.")
        elif player["id"] in (a, b) and (day - date.fromisoformat(player["last_match"])).days > RUSTY:
            warnings.append(f"{player['name']} has not completed a tour match since {player['last_match']}, so check for an injury or a long break.")
    p, spread, details = matchup(a, b, day, surface, best_of == 5, ratings)
    answer = winner_prediction(
        get_card(model(tour)), tour, start, now, (a, names[a]), (b, names[b]), p, spread,
        {"surface": surface, "best_of": best_of, "on_schedule": listed,
         **({"event": match["event"], "round": match["round"]} if listed else {}), "ratings": updated},
        ["injuries", "Challenger and ITF results", *([] if surface else ["surface"])],
        [*warnings, "This is the chance of winning if the match is completed. A retirement or walkover is not counted."], details,
    )
    for player in answer["event"]["participants"]:
        player["role"] = "player"
    answer["question"]["text"] = "Who wins the match?"
    return answer


def locate(a, b, starts_at, now, ratings, both):
    """The listed match that is meant, if any, its start, and warnings."""
    listed = [(datetime.fromisoformat(m["starts_at"]), m) for m in ratings["upcoming"] if {m["a"], m["b"]} == {a, b}]
    ahead = [(at, m) for at, m in listed if at > now]  # one with no time yet is listed at the end of its day
    already = f"{both} have already started their match. These models only predict matches that have not started."
    moved = "This match was listed for an earlier time and may already have begun. If it has, this ignores the score so far."
    unset = "The start time is not set yet, so starts_at is only the end of the day it is listed for. Check that the match has not started."

    def notes(match):
        return [unset] * (not match["time_set"]) + [moved] * match.get("may_have_begun", False)

    if starts_at is None:
        if ahead:
            at, match = ahead[0]
            return match, at.astimezone(EASTERN), notes(match)
        if any(now - at < timedelta(hours=12) for at, _ in listed):
            raise NotCovered(already)
        return None, now.astimezone(EASTERN).replace(microsecond=0), [
            f"Not a real match: {both} have no match listed. This is what we would say if they played today. "
            "The next round is listed once both players are known, usually the evening before."]
    start = start_time(starts_at, now)
    near = [(abs(at - start), i) for i, (at, _) in enumerate(ahead) if abs(at - start) < timedelta(hours=36)]  # rain moves matches by a day
    if near:
        at, match = ahead[min(near)[1]]
        return match, start, notes(match)
    if any(abs(at - start) < timedelta(hours=12) for at, _ in listed):
        raise NotCovered(already)
    return None, start, ["This match is not on our schedule, so check that it exists."]
