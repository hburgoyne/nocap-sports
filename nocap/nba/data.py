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
