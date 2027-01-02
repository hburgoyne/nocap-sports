"""Download and read college football results.

Data provided by CollegeFootballData.com. Its terms allow models and predictions
built from the data, but not republishing the data itself, so raw files stay out
of this repo. It shares one key and one monthly limit with CollegeBasketballData.com,
so set CBBD_API_KEY. Seasons are named for the year they start, so January's
playoff games belong to the year before.
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd

from nocap.engine import schedule

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "cfb"
URL = "https://api.collegefootballdata.com"
FIRST_SEASON = 2001
LAST = RAW.parent / "cfb-last.json"  # our last copy of this season, which archive.py brings back to compare with
INDEPENDENT = "FBS Independents"
TOP = "fbs"  # the top division. Who is in it changes from season to season


def _get(path, **query):
    request = urllib.request.Request(
        f"{URL}/{path}?{urllib.parse.urlencode(query)}",
        headers={"Authorization": f"Bearer {os.environ['CBBD_API_KEY']}", "User-Agent": "nocap-sports"},
    )
    for wait in (20, 60, None):  # many calls in a row are refused for a while
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429 or wait is None:
                raise
            time.sleep(wait)


def fetch_season(season, source="games"):
    """Every game of one season as the source sends it, bowls and playoffs included. Costs two API calls."""
    return [game for part in ("regular", "postseason") for game in _get(source, year=season, seasonType=part)]


def download(seasons):
    """Fetch any seasons that are not already saved on this machine."""
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{season}.json"
        if not path.exists():
            games = fetch_season(season)
            last = json.loads(LAST.read_text()) if season == seasons[-1] and LAST.exists() else []
            check_complete(season, games, last, date.today())
            path.write_text(json.dumps(games))


def check_complete(season, games, last, today):
    """Stop if part of a season did not come. The last ratings then stay up, and grow a warning with age.

    `last` is our previous copy. Before the bowls are announced, a season may have no postseason.
    """
    now, before = (Counter(game["seasonType"] for game in listed if game["season"] == season) for listed in (games, last))
    needed = ["regular", "postseason"] if today >= date(season + 1, 1, 1) else ["regular"]
    if gone := [part for part in needed if not now[part]] or [part for part in before if now[part] < before[part] / 2]:
        raise ValueError(f"Most or all of the {' and '.join(gone)} games of {season} are missing from the source's answer.")


def read_schedule(season):
    """Every game of a season between two teams in the top division that season, played or not.

    A playoff game appears once both teams are known. The source does not say
    when a game is called off. It only never finishes.
    """
    games = pd.DataFrame(json.loads((RAW / f"{season}.json").read_text()))
    known = games["homeId"].notna() & games["awayId"].notna() & games["startDate"].notna()
    named = games[["homeTeam", "awayTeam"]].map(lambda name: isinstance(name, str) and bool(name.strip())).all(axis=1)
    top = (games["homeClassification"] == TOP) & (games["awayClassification"] == TOP)
    if unusable := (top & ~(known & named)).sum():
        print(f"::warning::{unusable} games have no team name, id, or date, so they are left out until they do.")
    games = games[known & named & top]
    return pd.DataFrame({
        "id": games["id"],
        "startDate": games["startDate"],
        "startTimeTbd": games["startTimeTBD"].fillna(False).astype(bool),
        "status": games["completed"].eq(True).map({True: "final", False: "scheduled"}),
        "seasonType": games["seasonType"],
        "neutralSite": games["neutralSite"].fillna(False).astype(bool),
        **{f"{side}{column}": games[f"{side}{theirs}"] for side in ("home", "away") for column, theirs in {
            "Team": "Team", "TeamId": "Id", "Conference": "Conference", "Points": "Points"}.items()},
    })


def load(seasons):
    """Finished games, each season's conferences, and no roster facts.

    An independent counts as a conference of its own, because Notre Dame says
    little about the others.
    """
    download(seasons)
    schedules = {s: read_schedule(s) for s in seasons}
    games = pd.concat([schedule.finished(schedules[s], s) for s in seasons]).reset_index(drop=True)
    conferences = {s: {t: t if about["conference"] == INDEPENDENT else about["conference"] for t, about in schedule.teams(schedules[s]).items()} for s in seasons}
    return games, conferences, {}
