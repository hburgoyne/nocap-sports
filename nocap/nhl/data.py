"""Download and read NHL results and shots on goal.

Data from BALLDONTLIE. See nocap/balldontlie.py for its terms. NHL games need a paid plan there.
"""

import json
from pathlib import Path

import pandas as pd

from nocap import balldontlie
from nocap.engine import schedule

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "nhl"
FIRST_SEASON = 2010  # seasons are named for the year they end
# A team that moved or changed its name keeps one history, under today's name.
MOVED = {
    "Atlanta Thrashers": "Winnipeg Jets", "Phoenix Coyotes": "Utah Mammoth", "Arizona Coyotes": "Utah Mammoth",
    "Utah Hockey Club": "Utah Mammoth",
}
SHOTS = 0.4  # how much of what we learn from a game is shots on goal, and the rest is goals
GOALS_PER_SHOT = 0.09


def download(seasons):
    """Fetch any seasons that are not already saved on this machine."""
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{season}.json"
        if not path.exists():
            path.write_text(json.dumps(balldontlie.fetch_season("nhl/v1/games", season - 1)))


def read_schedule(season):
    """Every game of a season, played or not, in the columns that nocap/engine/schedule.py describes, and shots."""
    rows = []
    for game in json.loads((RAW / f"{season}.json").read_text()):
        home, away = (MOVED.get(game[side]["full_name"], game[side]["full_name"]) for side in ("home_team", "away_team"))
        start = game.get("start_time_utc")
        rows.append({
            "id": game["id"],
            "startDate": start or f"{game['game_date']}T17:00:00.000Z",  # noon Eastern when only the day is known
            "startTimeTbd": not start,
            "status": game["status_state"],
            "seasonType": "postseason" if game["postseason"] else "regular",
            "venue": game.get("venue"),
            "homeTeam": home, "homeTeamId": home, "homeConference": "NHL",
            "awayTeam": away, "awayTeamId": away, "awayConference": "NHL",
            "homePoints": game["home_score"], "awayPoints": game["away_score"],
            "homeShots": game.get("home_sog"), "awayShots": game.get("away_sog"),
        })
    games = pd.DataFrame(rows)
    return games.assign(neutralSite=_neutral(games, season))


def _neutral(games, season):
    """The source does not mark neutral sites. They are arenas that host three games or fewer all season, and the 2020 bubble."""
    hosted = games.groupby("venue")["id"].transform("size")
    rare = (hosted <= 3) & (games["seasonType"] == "regular")
    return rare | ((season == 2020) & (games["startDate"] >= "2020-07-01"))


def learned(games):
    """The margin that ratings learn from: goals, blended with shots, which are less down to luck."""
    shots = pd.to_numeric(games["homeShots"]) - pd.to_numeric(games["awayShots"])
    goals = games["margin"].astype(float)
    return ((1 - SHOTS) * goals + SHOTS * GOALS_PER_SHOT * shots).fillna(goals)


def load(seasons):
    """Finished games, the league each season, and no roster facts."""
    download(seasons)
    schedules = {s: read_schedule(s) for s in seasons}
    games = pd.concat([
        schedule.finished(schedules[s], s).join(schedules[s][["id", "homeShots", "awayShots"]]) for s in seasons
    ]).reset_index(drop=True)
    games["learn"] = learned(games)
    return games, {s: dict.fromkeys(schedule.teams(schedules[s]), "NHL") for s in seasons}, {}
