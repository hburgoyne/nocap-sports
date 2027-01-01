"""Download a season of games from BALLDONTLIE.

Its terms allow models and predictions built from the data, and it does not
speak for the leagues, so raw files stay out of this repo. Get a free key at
https://www.balldontlie.io and set it as BALLDONTLIE_API_KEY.
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

URL = "https://api.balldontlie.io"
WAIT = 60 / float(os.environ.get("BALLDONTLIE_PER_MINUTE", 4.8))  # seconds between requests: the free plan allows five a minute


def fetch_season(path, season):
    """Every game of a season, played or not, 100 to a request. The source names seasons for the year they start."""
    return fetch_all(path, {"seasons[]": season})


def fetch_all(path, query=()):
    """Every row that matches a query, given as a dict or as pairs, so that a name can repeat."""
    rows, cursor = [], None
    while True:
        page = _get(path, [*(query.items() if isinstance(query, dict) else query), ("per_page", 100), *([("cursor", cursor)] if cursor else [])])
        rows += page["data"]
        cursor = page.get("meta", {}).get("next_cursor")
        if not cursor:
            return rows


def _get(path, query, tries=6):
    request = urllib.request.Request(
        f"{URL}/{path}?{urllib.parse.urlencode(query)}",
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
