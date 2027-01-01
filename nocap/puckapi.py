"""NHL schedules, results, and box scores from Puck API, the second source for our NHL model.

Its terms allow commercial use, storage, and training while we have an account, but
not passing the data on. Get a free key at https://puckapi.com and set it as PUCK_API_KEY.
The free plan has 500 credits a month. A list of games costs five, and box scores are free.
"""

import json
import os
import time
import urllib.error
import urllib.request

from nocap.catalog import slug

URL = "https://mcp.puckapi.com/v1/"
STATES = {"FUT": "scheduled", "LIVE": "in_progress", "FINAL": "final", "OFF": "final"}  # both of the last two mean it is over
LENGTH = {"REG": 3, "OT": 4, "SO": 5}  # periods, counted as BALLDONTLIE does
AT_ONCE = 7  # box scores in one call
PAUSE = 1.1  # seconds. The plan allows 60 calls a minute


def _ask(tool, body):
    request = urllib.request.Request(URL + tool, data=json.dumps(body).encode(), headers={
        "x-api-key": os.environ["PUCK_API_KEY"], "Content-Type": "application/json", "User-Agent": "nocap-sports"})
    for wait in (20, 60, 0):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                left = response.headers.get("x-credits-remaining")
                return json.load(response)["data"], left
        except urllib.error.HTTPError as error:
            if not wait or error.code not in (429, 500, 502, 503):
                raise
            time.sleep(wait)


def games(**query):
    """Every game that matches, such as `season="20262027"` or `date_from=` and `date_to=`, without the preseason."""
    found, offset = [], 0
    while offset is not None:
        page, left = _ask("get_games", query | {"limit": 500, "offset": offset})
        found, offset = found + page["games"], page["next_offset"]
    print(f"Puck API: {left} credits left this month.")
    return [game for game in found if game["gameType"] != "preseason"]


def box_scores(ids):
    """{game id: everything it has on that game}. Leaves out games it has no box score for yet."""
    found, left = {}, list(ids)
    while left:
        now, left = left[:AT_ONCE], left[AT_ONCE:]
        answer, _ = _ask("get_game_detail", {"game_ids": now})
        got = {game["game_id"]: game for game in answer["games"]}
        found |= got
        if got:  # a long answer leaves some out, and they can be asked for again
            left = [i for i in answer.get("not_returned") or () if i in now and i not in got] + left
        time.sleep(PAUSE)
    return {i: game for i, game in found.items() if (game.get("box_score") or {}).get("teams")}


def injuries():
    """Today's injury report. It costs two credits."""
    return _ask("get_injuries", {})[0]


def same_shape(game, shots, number=None):
    """One of its games, as BALLDONTLIE would describe it. `number` is the id to give it, in place of its own."""
    home, away = shots or (None, None)
    return {
        "id": number or int(game["id"]), "game_date": game["gameDate"][:10], "start_time_utc": game["startTime"],
        "status_state": STATES.get(game["gameState"], game["gameState"].lower()), "postseason": game["gameType"] == "playoff",
        "venue": game["venue"], "home_team": {"full_name": game["homeTeamName"]}, "away_team": {"full_name": game["awayTeamName"]},
        "home_score": game["homeScore"], "away_score": game["awayScore"], "home_sog": home, "away_sog": away,
        "period": LENGTH.get(game["endedIn"]), "source": "Puck API",
    }


def key(game):
    """What names a game in both sources: the teams and the day."""
    return slug(game["home_team"]["full_name"]), slug(game["away_team"]["full_name"]), game["game_date"][:10]
