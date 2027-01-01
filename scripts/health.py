"""Fail if the live server, the daily ratings, or the NBA pregame updates have stopped, so that GitHub tells us.

    python scripts/health.py ratings/ record/

Both folders are copies of the branches with those names. The jobs report their
own failures. This catches the ones that never ran.
"""

import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from nocap.catalog import current_season
from nocap.engine.predictor import STALE

SERVER = "https://nocap.tools/mcp"
LEAGUES = ("cbb", "mlb", "nba", "nfl", "nhl")
NEAR = timedelta(hours=1)  # a prediction this close to the start came from pregame.yml


def old_ratings(folder, now):
    """Leagues whose ratings missed their update. Between seasons, the last file is from another season, or from months with no games."""
    from league import parts

    problems = []
    for league in LEAGUES:
        path = Path(folder) / f"{league}-ratings.json"
        if now.month in parts(league)[1].OFF_SEASON or not path.exists():
            continue
        ratings = json.loads(path.read_text())
        age = now - datetime.fromisoformat(ratings["updated_at"])
        if ratings["season"] == current_season(league, now) and age > STALE:
            problems.append(f"{league}: the ratings are {age.total_seconds() / 3600:.0f} hours old. Look at the Daily ratings workflow.")
    return problems


def no_pregame(folder, now):
    """Whether no NBA game of the past day was predicted again just before it started."""
    files = sorted((Path(folder) / "nba" / str(current_season("nba", now))).glob("*.csv"))
    if not files:
        return []
    saved = pd.concat(pd.read_csv(path, usecols=["saved_at", "game_id", "starts_at"]) for path in files)
    saved, starts = pd.to_datetime(saved["saved_at"], utc=True), pd.to_datetime(saved["starts_at"], utc=True)
    past = starts.between(now - timedelta(days=1), now)
    if not past.any() or (past & (starts - saved <= NEAR)).any():
        return []
    return ["nba: no game in the past day was predicted again before it started. Look at the NBA pregame workflow. "
            "If it has not run, the AWS timer or its GitHub token has stopped: see docs/pregame.md."]


def no_server(url=SERVER):
    """Whether the live server fails to list its tools. This runs no tool, so it does not count as use."""
    request = urllib.request.Request(
        url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "nocap-health"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            if json.load(response)["result"]["tools"]:
                return []
        problem = "no tools"
    except (OSError, ValueError, KeyError) as error:
        problem = f"{type(error).__name__} {getattr(error, 'code', '')}".strip()
    return [f"The live server does not work: {problem}. Look at its logs on Vercel."]


def main(ratings, record):
    now = datetime.now(timezone.utc)
    if problems := no_server() + old_ratings(ratings, now) + no_pregame(record, now):
        sys.exit("\n".join(problems))
    print("The server answers, and the ratings and the pregame updates are current.")


if __name__ == "__main__":
    main(*sys.argv[1:])
