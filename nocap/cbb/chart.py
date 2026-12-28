"""Choose the matchups for the homepage chart: a smooth curve made from real games.

The curve runs from near-certain wins to near-certain losses in even steps. Each
step takes the soonest scheduled game that fits it, seen from either team's
side. A step that no game fits gets a matchup that is not on the schedule.
"""

from datetime import timedelta

import numpy as np
import pandas as pd

from nocap.basketball.predictor import estimate
from nocap.basketball.record import AHEAD, LEAD
from nocap.catalog import slug
from nocap.stats import logit

LINES, EDGE = 56, 4.0  # log-odds of 4 is about 98%
STRONG = 80  # made-up matchups use only the best teams
FEATURE_WITHIN = timedelta(days=7)


def step(p):
    """Which line of the chart a probability belongs on, or None if it is off the end."""
    place = round((EDGE - logit(p)) / (2 * EDGE) * (LINES - 1))
    return place if 0 <= place < LINES else None


def choose(schedule, ratings, now):
    teams = {team["id"]: team for team in ratings["teams"]}
    starts = pd.to_datetime(schedule["startDate"], utc=True)
    games = schedule.assign(starts=starts)[(schedule["status"] == "scheduled") & (starts > now + LEAD)]
    lines, featured, best = {}, None, -np.inf
    for i, game in enumerate(games.sort_values(["starts", "id"]).to_dict("records")):
        home, away = slug(game["homeTeam"]), slug(game["awayTeam"])
        if home not in teams or away not in teams or home == away:
            continue
        day = game["starts"].tz_convert("America/New_York").date()
        recorded = game["starts"] <= now + AHEAD  # the live record saves these today
        sides = _sides(teams[home], teams[away], day, bool(game["neutralSite"]), ratings)
        for side in sides:
            side |= {"date": day.isoformat(), "recorded": bool(recorded)}
        # Alternate which side gets the first choice, so both halves of the curve fill evenly.
        placed = _place(lines, sides[:: 1 if i % 2 else -1])
        if placed and game["starts"] <= now + FEATURE_WITHIN:
            # Feature a game between two good teams with a likely winner, but not a sure one.
            appeal = min(teams[home]["rating"], teams[away]["rating"]) - 30 * abs(placed["p"] - 0.7)
            if appeal > best:
                featured, best = placed, appeal

    strong = sorted(teams.values(), key=lambda team: -team["rating"])[:STRONG]
    day = now.date() + FEATURE_WITHIN
    for gap in range(1, STRONG):
        for one, other in zip(strong, strong[gap:]):
            if len(lines) == LINES:
                break
            _place(lines, _sides(one, other, day, True, ratings))

    ordered = sorted(lines.values(), key=lambda line: -line["p"])
    return {
        "updated": now.date().isoformat(),
        "featured": ordered.index(featured or ordered[len(ordered) // 4]),
        "lines": [
            {**line, **{key: round(100 * line[key], 1) for key in ("p", "low", "high")}} for line in ordered
        ],
    }


def _place(lines, sides):
    """Put the game on the first free step that fits one of its sides."""
    for side in sides:
        place = step(side["p"])
        if place is not None and place not in lines:
            lines[place] = side
            return side
    return None


def _sides(home, away, day, neutral, ratings):
    """The same game twice: the home team's chance, and the away team's."""
    p, (low, high) = estimate(home["id"], away["id"], day, neutral, ratings)
    at_home, on_road = (f"{home['name']} to beat {away['name']}", f"{away['name']} to beat {home['name']}")
    if not neutral:
        at_home += " at home"
        on_road = f"{away['name']} to win at {home['name']}"
    return [
        {"claim": at_home, "p": float(p), "low": float(low), "high": float(high)},
        {"claim": on_road, "p": float(1 - p), "low": float(1 - high), "high": float(1 - low)},
    ]
