"""Download and read NBA results.

Data from BALLDONTLIE. See nocap/balldontlie.py for its terms and the key it needs.
"""

import json
from pathlib import Path

import pandas as pd

from nocap import balldontlie
from nocap.engine import schedule

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "nba"
FIRST_SEASON = 2003  # seasons are named for the year they end


def download(seasons):
    """Fetch any seasons that are not already saved on this machine."""
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{season}.json"
        if not path.exists():
            path.write_text(json.dumps(balldontlie.fetch_season("v1/games", season - 1)))


def read_schedule(season):
    """Every game of a season, played or not, in the columns that nocap/engine/schedule.py describes."""
    return _table(json.loads((RAW / f"{season}.json").read_text()), season)


def read_days(days, season):
    """The games on these Eastern dates, downloaded now, in the same columns."""
    games = balldontlie.fetch_all("v1/games", [("dates[]", day.isoformat()) for day in days])
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "games-today.json").write_text(json.dumps(games))
    return _table(games, season)


def team_names():
    """Each of today's teams, by the source's id. The source lists teams that no longer exist too, with no conference."""
    return {team["id"]: {"name": team["full_name"]} for team in balldontlie.fetch_all("v1/teams") if (team["conference"] or "").strip()}


def _table(games, season):
    rows = []
    for game in games:
        home, away, day = game["home_team"], game["visitor_team"], game["date"][:10]
        rows.append({
            "id": game["id"],
            "startDate": game.get("datetime") or f"{day}T17:00:00.000Z",  # noon Eastern when only the day is known
            "startTimeTbd": not game.get("datetime"),
            "status": _status(game),
            "seasonType": "postseason" if game["postseason"] else "regular",
            "neutralSite": _neutral(season, day, game.get("ist_stage")),
            "homeTeam": home["full_name"], "homeTeamId": home["id"], "homeConference": "NBA",
            "awayTeam": away["full_name"], "awayTeamId": away["id"], "awayConference": "NBA",
            "homePoints": game["home_team_score"], "awayPoints": game["visitor_team_score"],
        })
    return pd.DataFrame(rows)


def _status(game):
    state = game.get("status_state") or ""
    return "final" if state == "final" or game["status"] == "Final" else state


def _neutral(season, day, cup_stage):
    """The source does not mark neutral sites, so only the ones we can be sure of count."""
    bubble = season == 2020 and day >= "2020-07-01"
    cup = cup_stage == "Championship" or (season <= 2026 and cup_stage in ("East Semifinal", "West Semifinal"))
    return bubble or cup


def load(seasons):
    """Finished games, the league each season, and no roster facts."""
    download(seasons)
    schedules = {s: read_schedule(s) for s in seasons}
    games = pd.concat([schedule.finished(schedules[s], s).join(schedules[s]["id"]) for s in seasons]).reset_index(drop=True)
    return games, {s: dict.fromkeys(schedule.teams(schedules[s]), "NBA") for s in seasons}, {}
