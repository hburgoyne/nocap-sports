"""Count how the hosted tools are used: daily totals, never a record of one request.

The fields are in supabase/migrations. Only the live server at nocap.tools counts.
Copies that people run themselves send nothing.
"""

import json
import os
import sys
import urllib.request
from typing import Literal, get_args

from nocap import feedback

URL = feedback.URL.replace("feedback", "rpc/count_use")
LIVE = os.environ.get("VERCEL_ENV") == "production" and os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") == "nocap.tools"

# What an agent can ask list_models about. Each sport we cover maps to the start of its models' ids.
COVERED = {"nfl": "nfl-", "nba": "nba-", "nhl": "nhl-", "mlb": "mlb-", "mens_college_basketball": "cbb-"}
Sport = Literal[
    "nfl", "nba", "nhl", "mlb", "mens_college_basketball",
    "college_football", "wnba", "womens_college_basketball", "tennis", "soccer", "mma", "boxing", "golf",
    "cricket", "esports", "motorsports", "other_sport", "not_sports",
]
Question = Literal["winner", "spread", "total", "player_stats", "live_game", "season_or_title", "other"]
NEWS = ("home_out", "away_out", "home_quarterback", "away_quarterback", "home_starter", "away_starter")


def describe(asked, result):
    """The parts of a request that we count. Every value comes from a fixed list, so nothing the agent wrote can pass."""
    about = {}
    if isinstance(result, dict) and "on_schedule" in result.get("inputs", ()):
        about["game"] = "scheduled" if result["inputs"]["on_schedule"] else "not_scheduled"
    if any(asked.get(name) is not None for name in NEWS):
        about["own_news"] = True
    for name, choices in (("sport", Sport), ("question", Question)):
        if asked.get(name) in get_args(choices):
            about[name] = asked[name]
    return about


def count(tool, outcome, asked, result=None):
    """Add one to today's total. If that fails, the agent still gets its answer."""
    if not LIVE:
        return
    try:
        request = urllib.request.Request(
            URL, data=json.dumps({"tool": tool, "outcome": outcome, **describe(asked, result)}).encode(),
            headers={"apikey": feedback.KEY, "Content-Type": "application/json"},
        )
        urllib.request.urlopen(request, timeout=1).close()
    except Exception as error:
        print(f"no answer about the usage count: {type(error).__name__}", file=sys.stderr)
