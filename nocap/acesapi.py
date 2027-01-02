"""Tennis results and schedules from AcesAPI, which SportsDataHQ also serves with a key of its own.

One set of terms covers both (https://acesapi.com/terms names them). They allow commercial use, storage, and training while we have an account, but not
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
LEAGUES = {"atp": "tennis", "wta": "wta"}  # the source's names for the tours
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


def ask(tool, body):
    """One answer, from the first site that gives one."""
    sites = [site for site in SITES if os.environ.get(site)]
    for site in sites:
        try:
            answer, left = _ask_one(site, tool, body)
            print(f"{site.removesuffix('_API_KEY')}: {left} credits left this month.", flush=True)
            return answer
        except Exception as error:  # name only the kind of error, because this log is public
            print(f"::warning::{site.removesuffix('_API_KEY')} did not answer: {type(error).__name__} {getattr(error, 'code', '')}", flush=True)
    raise ValueError("No tennis source answered." if sites else f"Set {' or '.join(SITES)}.")


def matches(tour, season, draw):
    """Every match of one season. `draw` is main, qualifying, or all."""
    found, offset = {}, 0
    while offset is not None:
        page = ask("get_matches", {"league": LEAGUES[tour], "season": season, "draw": draw, "limit": PAGE, "offset": offset})
        found |= {match["match_id"]: match for match in page["matches"]}
        offset = page["next_offset"]
    return list(found.values())


def schedule(tour, first, last):
    """Every match from one UTC date to another, at most 30 days later, played or not."""
    return ask("get_schedule", {"league": LEAGUES[tour], "from": first, "to": last})["matches"]


def odds(tour, tournament_id):
    """Opening and closing prices, by bookmaker, for every match of one event that has them. Five credits for each 50 matches."""
    found, offset = [], 0
    while offset is not None:
        page = ask("get_odds", {"league": LEAGUES[tour], "tournament_id": tournament_id, "limit": 50, "offset": offset})
        found, offset = found + page["matches"], page["next_offset"]
    return found
