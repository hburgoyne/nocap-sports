"""Tennis results and schedules from AcesAPI, which SportsDataHQ also serves with a key of its own.

Its terms allow commercial use, storage, and training while we have an account, but not
passing the data on. Set SPORTSDATAHQ_API_KEY (1,000 free credits a month, for every
sport together), ACES_API_KEY (500, tennis only), or both. They hold the same data, so the
second only stands in when the first does not answer. A list of matches costs two credits.
"""

import json
import os
import time
import urllib.error
import urllib.request

SITES = {"SPORTSDATAHQ_API_KEY": "https://api.sportsdatahq.com/v1/tennis/", "ACES_API_KEY": "https://mcp.acesapi.com/v1/"}
PAUSE = 1.1  # seconds. The plan allows 60 calls a minute
PAGE = 500


def _ask_one(site, tool, body):
    request = urllib.request.Request(SITES[site] + tool, data=json.dumps(body).encode(), headers={
        "x-api-key": os.environ[site], "Content-Type": "application/json", "User-Agent": "nocap-sports"})
    for wait in (20, 60, 0):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                time.sleep(PAUSE)
                return json.load(response)["data"], response.headers.get("x-credits-remaining")
        except urllib.error.HTTPError as error:
            if not wait or error.code not in (429, 500, 502, 503):
                raise
            time.sleep(wait)
