"""Download and read NHL results and shots on goal.

Data from BALLDONTLIE. See nocap/balldontlie.py for its terms. NHL games need a paid plan there.
When it has no result for a game that is over, the score comes from The Odds API, without shots.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from nocap import balldontlie, oddsapi
from nocap.catalog import current_season
from nocap.engine import schedule

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "nhl"
BACKUP = RAW / "backup-scores.json"  # every final score The Odds API has given us
COPIES = RAW.parent / "nhl-copies.json"  # when our own copy was saved, if it stands in for the main source today
FIRST_SEASON = 2010  # seasons are named for the year they end
EARLIEST = 2001  # the first season we ask the source for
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


def refresh(season):
    """Fetch this season again, and the backup's latest scores. Returns whether the main source answered."""
    try:
        scores = oddsapi.final_scores("nhl")
        BACKUP.write_text(json.dumps((json.loads(BACKUP.read_text()) if BACKUP.exists() else {}) | scores))
    except Exception as error:  # a broken backup must not stop the update. Name only the kind of error: the message can hold the key
        print(f"::warning::The Odds API gave no scores: {type(error).__name__}")
    try:
        games = balldontlie.fetch_season("nhl/v1/games", season - 1)
    except Exception as error:
        print(f"::warning::BALLDONTLIE gave no games: {type(error).__name__}")
        return False
    if games:
        (RAW / f"{season}.json").write_text(json.dumps(games))
    return bool(games)


def old_inputs(season, now):
    """Shots on goal, and how recent they are, if the backup is standing in for more than last night's games."""
    games = read_schedule(season)
    starts = pd.to_datetime(games["startDate"], utc=True)
    late = games["backup"] & (starts < now - pd.Timedelta(hours=36))
    if not late.any() and not COPIES.exists():
        return {}
    known = starts[(games["status"] == "final") & ~games["backup"]]
    return {"shots on goal": f"{known.max().tz_convert('America/New_York'):%Y-%m-%d}" if len(known) else "before this season"}


def download_everything():
    """Every season of games the source has, then its players, standings, and box scores, which take hours.

    Our model reads only the games. The rest is kept for later ideas, while we have the plan.
    """
    RAW.mkdir(parents=True, exist_ok=True)

    def keep(name, path, query=()):
        file = RAW / name
        if not file.exists() and (rows := balldontlie.fetch_all(path, query)):
            file.write_text(json.dumps(rows))
            print(f"{name}: {len(rows):,} rows", flush=True)

    seasons = range(EARLIEST, current_season("nhl", datetime.now(timezone.utc)) + 1)
    for season in seasons:
        keep(f"{season}.json", "nhl/v1/games", {"seasons[]": season - 1})
    if os.environ.get("GAMES_ONLY") == "true":
        return
    keep("teams.json", "nhl/v1/teams")
    keep("players.json", "nhl/v1/players")
    for season in seasons:
        keep(f"{season}-standings.json", "nhl/v1/standings", {"season": season - 1})
    for season in reversed(seasons):
        if (RAW / f"{season}.json").exists():
            keep(f"{season}-box-scores.json", "nhl/v1/box_scores", {"season": season - 1})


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
            "homeShots": game.get("home_sog"), "awayShots": game.get("away_sog"), "periods": game.get("period"),
        })
    games = pd.DataFrame(rows)
    games = games.assign(neutralSite=_neutral(games, season))
    scores = json.loads(BACKUP.read_text()) if BACKUP.exists() else {}
    games = oddsapi.fill(games, scores, datetime.now(timezone.utc))
    games.loc[games["backup"], ["homeShots", "awayShots"]] = None  # the main source may have stopped mid-game
    return games


def _neutral(games, season):
    """The source does not mark neutral sites. They are arenas that host three games or fewer all season, and the 2020 bubble."""
    hosted = games.groupby("venue")["id"].transform("size")
    rare = (hosted <= 3) & (games["seasonType"] == "regular")
    return rare | ((season == 2020) & (games["startDate"] >= "2020-07-01"))


def learned(games, size=SHOTS):
    """The margin that ratings learn from: goals, blended with shots, which are less down to luck."""
    shots = pd.to_numeric(games["homeShots"]) - pd.to_numeric(games["awayShots"])
    goals = games["margin"].astype(float)
    return ((1 - size) * goals + size * GOALS_PER_SHOT * shots).fillna(goals)


def load(seasons):
    """Finished games, the league each season, and no roster facts."""
    download(seasons)
    schedules = {s: read_schedule(s) for s in seasons}
    games = pd.concat([
        schedule.finished(schedules[s], s).join(schedules[s][["id", "homeShots", "awayShots", "periods"]]) for s in seasons
    ]).reset_index(drop=True)
    games["learn"] = learned(games)
    return games, {s: dict.fromkeys(schedule.teams(schedules[s]), "NHL") for s in seasons}, {}
