"""Save predictions for the next two days of college games, and score finished ones.

    python scripts/record_cbb.py ratings.json record/

Run it after `backtest_cbb.py --ratings`, which downloads the schedule.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from nocap.cbb import data, record


def main(ratings_path, folder):
    now = datetime.now(timezone.utc)
    ratings = json.loads(Path(ratings_path).read_text())
    season, folder = ratings["season"], Path(folder)
    schedule = data.read_schedule(season)

    runs = folder / "cbb" / str(season)
    runs.mkdir(parents=True, exist_ok=True)
    upcoming = record.predict_upcoming(schedule, ratings, now)
    if len(upcoming):
        upcoming.to_csv(runs / f"{now:%Y-%m-%dT%H%M%SZ}.csv", index=False, float_format="%.5f")

    files = sorted(runs.glob("*.csv"))
    if not files:
        return print("No games to predict yet.")
    summary = record.summarize(pd.concat(map(pd.read_csv, files)), schedule, now)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (folder / "README.md").write_text(record.page(summary, season))
    print(f"Predicted {len(upcoming) // 2} games. "
          f"Scored {summary['games_scored']}, missed {summary['games_missed']}.")


if __name__ == "__main__":
    main(*sys.argv[1:])
