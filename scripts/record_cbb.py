"""Save predictions for the next two days of college games, and score finished ones.

    python scripts/record_cbb.py ratings/ record/

Run it after `backtest_cbb.py --ratings`, which downloads the schedule.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from backtest_cbb import load

from nocap.catalog import runs_on
from nocap.cbb import community, data, record


def main(ratings_folder, folder):
    now = datetime.now(timezone.utc)
    ratings = {path.stem: json.loads(path.read_text()) for path in sorted(Path(ratings_folder).glob("*.json"))}
    season, folder = next(iter(ratings.values()))["season"], Path(folder)
    schedule = data.read_schedule(season)

    runs = folder / "cbb" / str(season)
    runs.mkdir(parents=True, exist_ok=True)
    contributed = []
    if community.names():
        history = load(range(data.FIRST_SEASON, season + 1))
        for name in community.names():
            about = community.card(name)
            if about and runs_on(about["id"], now.date()):  # tested on past seasons, so it has earned a row
                contributed.append((about["id"], about["version"], community.upcoming(name, season, *history)))
    upcoming = record.predict_upcoming(schedule, ratings, now, contributed)
    if len(upcoming):
        upcoming.to_csv(runs / f"{now:%Y-%m-%dT%H%M%SZ}.csv", index=False, float_format="%.5f")

    files = sorted(runs.glob("*.csv"))
    if not files:
        return print("No games to predict yet.")
    summary = record.summarize(pd.concat(map(pd.read_csv, files)), schedule, now)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (folder / "README.md").write_text(record.page(summary, season))
    print(f"Predicted {upcoming["game_id"].nunique() if len(upcoming) else 0} games with {1 + len(ratings) + len(contributed)} models. "
          f"Scored {summary['games_scored']}, missed {summary['games_missed']}.")


if __name__ == "__main__":
    main(*sys.argv[1:])
