"""Finish games from a second source when the first is behind.

Each score is {"start", "home", "away", "home_points", "away_points"}, with team names
as ids, and "shots" as [home, away] if the source has them.
"""

import pandas as pd

from nocap.catalog import slug

NEAR = pd.Timedelta(hours=18)  # the two sources can list different start times for one game


def fill(games, scores, now):
    """Finish games that our main source has not, in the columns that nocap/engine/schedule.py describes.

    The main source wins wherever it has a result. Adds or updates a `backup` column,
    which marks the games that we know only the score of.
    """
    games = games.assign(backup=games.get("backup", False))
    games[["homeShots", "awayShots"]] = games[["homeShots", "awayShots"]].astype(object)
    found = match(games, scores)
    open_ = ~games["status"].isin(["final", "postponed", "canceled", "cancelled"]) & (pd.to_datetime(games["startDate"], utc=True) < now)
    for i, score in found.items():
        shots = score.get("shots")
        if open_[i]:  # the main source may have stopped mid-game, so its shots go too
            games.loc[i, ["status", "homePoints", "awayPoints", "homeShots", "awayShots", "backup"]] = [
                "final", score["home_points"], score["away_points"], *(shots or (None, None)), not shots]
        elif shots and games.at[i, "status"] == "final" and pd.isna(games.at[i, "homeShots"]):
            games.loc[i, ["homeShots", "awayShots", "backup"]] = [*shots, False]
    return games


def disagreements(games, scores):
    """How many finished games both sources have, and how many of those differ: in score, or by over two shots for a team."""
    both = {i: s for i, s in match(games, scores).items() if games.at[i, "status"] == "final" and not games.at[i, "backup"]}
    shots = {i: s["shots"] for i, s in both.items() if s.get("shots")}
    return len(both), sum(
        (games.at[i, "homePoints"], games.at[i, "awayPoints"]) != (s["home_points"], s["away_points"])
        or i in shots and max(abs(games.at[i, "homeShots"] - shots[i][0]), abs(games.at[i, "awayShots"] - shots[i][1])) > 2 for i, s in both.items())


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
