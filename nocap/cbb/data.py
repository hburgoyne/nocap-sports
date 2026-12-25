"""Download and read men's college basketball results.

Data provided by CollegeBasketballData.com. Its terms allow models and
predictions built from the data, but not republishing the data itself, so raw
files stay out of this repo. Get a free key at https://collegebasketballdata.com/key
and set it as CBBD_API_KEY.
"""

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "cbb"
URL = "https://api.collegebasketballdata.com/games"
MOST_ROWS = 3000  # the API silently stops here
SEASONS = range(2005, 2027)  # named for the year they end


def _fetch(start, end):
    query = urllib.parse.urlencode({"startDateRange": start, "endDateRange": end})
    request = urllib.request.Request(
        f"{URL}?{query}",
        headers={"Authorization": f"Bearer {os.environ['CBBD_API_KEY']}", "User-Agent": "nocap-sports"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        games = json.load(response)
    if len(games) >= MOST_ROWS:
        raise ValueError(f"{start} to {end} has more games than one request can return.")
    return games


def fetch_season(season):
    """Every game of one season, a month at a time. Costs six API calls."""
    months = [(season - 1, 11), (season - 1, 12), *((season, m) for m in range(1, 5))]
    ends = [*months[1:], (season, 5)]
    games = {}
    for (y, m), (next_y, next_m) in zip(months, ends):
        for game in _fetch(f"{y}-{m:02d}-01T00:00:00Z", f"{next_y}-{next_m:02d}-01T00:00:00Z"):
            games[game["id"]] = game
    return list(games.values())


def download(seasons=SEASONS):
    """Fetch any seasons that are not already saved on this machine."""
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{season}.json"
        if not path.exists():
            path.write_text(json.dumps(fetch_season(season)))
