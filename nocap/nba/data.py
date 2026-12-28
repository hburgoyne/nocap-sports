"""Download and read NBA results.

Data from BALLDONTLIE. Its terms allow models and predictions built from the
data, and it does not speak for the league, so raw files stay out of this repo.
Get a free key at https://www.balldontlie.io and set it as BALLDONTLIE_API_KEY.
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

from nocap.basketball import schedule

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "nba"
URL = "https://api.balldontlie.io/v1/games"
WAIT = 12.5  # seconds between requests: the free plan allows five a minute
FIRST_SEASON = 2003  # seasons are named for the year they end


def fetch_season(season):
    """Every game of one season except preseason, played or not. About 14 requests."""
    games, cursor = [], None
    while True:
        query = {"seasons[]": season - 1, "per_page": 100, **({"cursor": cursor} if cursor else {})}
        page = _get(query)
        games += page["data"]
        cursor = page["meta"].get("next_cursor")
        if not cursor:
            return games


def _get(query, tries=6):
    request = urllib.request.Request(
        f"{URL}?{urllib.parse.urlencode(query)}",
        headers={"Authorization": os.environ["BALLDONTLIE_API_KEY"], "User-Agent": "nocap-sports"},
    )
    for attempt in range(tries):
        time.sleep(WAIT)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                raise
            time.sleep(30)


def download(seasons):
    """Fetch any seasons that are not already saved on this machine."""
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{season}.json"
        if not path.exists():
            path.write_text(json.dumps(fetch_season(season)))


def read_schedule(season):
    """Every game of a season, played or not, in the columns that nocap/basketball/schedule.py describes."""
    rows = []
    for game in json.loads((RAW / f"{season}.json").read_text()):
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
    games = pd.concat([schedule.finished(schedules[s], s) for s in seasons]).reset_index(drop=True)
    return games, {s: dict.fromkeys(schedule.teams(schedules[s]), "NBA") for s in seasons}, {}
