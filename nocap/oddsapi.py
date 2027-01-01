"""Recent final scores from The Odds API, a backup for when our main source falls behind.

Its terms allow commercial use, storage, and training, but not passing the data on.
Get a free key at https://the-odds-api.com and set it as ODDS_API_KEY. The free plan
has 500 credits a month, and one call costs two. Only scores are read, never odds.
"""

import json
import os
import urllib.request

import pandas as pd

from nocap.catalog import slug

URL = "https://api.the-odds-api.com/v4/sports/{}/scores/?daysFrom=3&apiKey={}"
SPORTS = {"nhl": "icehockey_nhl"}
NEAR = pd.Timedelta(hours=18)  # the two sources can list different start times for one game


def final_scores(league):
    """Games finished in the last three days, by the source's id, with team names as ids."""
    with urllib.request.urlopen(URL.format(SPORTS[league], os.environ["ODDS_API_KEY"]), timeout=60) as response:
        print(f"The Odds API: {response.headers.get('x-requests-remaining')} credits left this month.")
        games = json.load(response)
    found = {}
    for game in games:
        points = {slug(side["name"]): side["score"] for side in game["scores"] or ()}
        home, away = slug(game["home_team"]), slug(game["away_team"])
        if game["completed"] and points.get(home) and points.get(away):
            found[game["id"]] = {"start": game["commence_time"], "home": home, "away": away,
                                 "home_points": int(points[home]), "away_points": int(points[away])}
    return found


def fill(games, scores, now):
    """Finish games that our main source has not, in the columns that nocap/engine/schedule.py describes.

    The main source wins wherever it has a result. Adds a `backup` column that marks the games we filled.
    """
    games = games.assign(backup=False)
    found = match(games, scores)
    open_ = ~games["status"].isin(["final", "postponed", "canceled", "cancelled"]) & (pd.to_datetime(games["startDate"], utc=True) < now)
    for i, score in found.items():
        if open_[i]:
            games.loc[i, ["status", "homePoints", "awayPoints", "backup"]] = "final", score["home_points"], score["away_points"], True
    return games


def disagreements(games, scores):
    """How many finished games both sources have, and how many of those have different scores."""
    both = {i: s for i, s in match(games, scores).items() if games.at[i, "status"] == "final" and not games.at[i, "backup"]}
    return len(both), sum((games.at[i, "homePoints"], games.at[i, "awayPoints"]) != (s["home_points"], s["away_points"]) for i, s in both.items())


def match(games, scores):
    """The row of each game in `scores`, where we list it."""
    starts, teams = pd.to_datetime(games["startDate"], utc=True), {}
    for i, home, away in zip(games.index, games["homeTeam"].map(slug), games["awayTeam"].map(slug)):
        teams.setdefault((home, away), []).append(i)
    found = {}
    for score in scores.values():
        start = pd.Timestamp(score["start"])
        near = [i for i in teams.get((score["home"], score["away"]), ()) if abs(starts[i] - start) <= NEAR]
        if near:
            found[min(near, key=lambda i: abs(starts[i] - start))] = score
    return found
