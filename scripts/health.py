"""Fail if the daily ratings or the NBA pregame updates have stopped, so that GitHub tells us.

    python scripts/health.py ratings/ record/

Both folders are copies of the branches with those names. The jobs report their
own failures. This catches the ones that never ran. check_server.py checks the server.
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from league import parts
from pregame import LAST

from nocap.catalog import current_season
from nocap.engine.predictor import STALE
from nocap.engine.record import LEAD

# The months when each league plays all month, every year.
PLAYING = {"atp": set(range(1, 11)), "wta": set(range(1, 11)), "cbb": {11, 12, 1, 2, 3}, "cfb": {9, 10, 11, 12}, "mlb": {5, 6, 7, 8, 9}, "nba": {11, 12, 1, 2, 3, 4, 5},
           "nfl": {10, 11, 12, 1}, "nhl": {11, 12, 1, 2, 3, 4, 5}}


def old_ratings(folder, now):
    """Leagues whose ratings are missing or missed their update.

    Around opening day there may be no schedule yet, so then there may be no
    file, or only last season's. In the PLAYING months there must be a current one.
    """
    problems = []
    for league, playing in PLAYING.items():
        if now.month in parts(league)[1].OFF_SEASON:
            continue
        path, problem = Path(folder) / f"{league}-ratings.json", None
        ratings = json.loads(path.read_text()) if path.exists() else None
        if ratings is None or ratings["season"] != current_season(league, now):
            if now.month in playing:
                problem = "there are no ratings for this season"
        elif (age := now - datetime.fromisoformat(ratings["updated_at"])) > STALE:
            problem = f"the ratings are {age.total_seconds() / 3600:.0f} hours old"
        if problem:
            problems.append(f"{league}: {problem}. Look at the Daily ratings workflow.")
    return problems


def no_pregame(folder, now):
    """Whether no NBA game of the past day was predicted again just before it started, and in time to count."""
    files = sorted((Path(folder) / "nba" / str(current_season("nba", now))).glob("*.csv"))
    if not files:
        return []
    saved = pd.concat(pd.read_csv(path, usecols=["saved_at", "game_id", "starts_at"]) for path in files)
    saved, starts = pd.to_datetime(saved["saved_at"], utc=True), pd.to_datetime(saved["starts_at"], utc=True)
    past = starts.between(now - timedelta(days=1), now)
    if not past.any() or (past & (starts - saved).between(LEAD, LAST)).any():
        return []
    return ["nba: no game in the past day was predicted again just before it started, and in time to count. Look at the NBA pregame workflow. "
            "If it has not run, the AWS timer or its GitHub token has stopped: see docs/pregame.md."]


def main(ratings, record):
    now = datetime.now(timezone.utc)
    if problems := old_ratings(ratings, now) + no_pregame(record, now):
        sys.exit("\n".join(problems))
    print("The ratings and the pregame updates are current.")


if __name__ == "__main__":
    main(*sys.argv[1:])
