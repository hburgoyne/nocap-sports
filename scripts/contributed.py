"""Run the contributed college models, away from anything they could change.

    python scripts/contributed.py download      # needs CBBD_API_KEY
    python scripts/contributed.py predict       # no key: writes contributed.csv

The second step runs other people's code, so daily.yml gives it a job of its own
that cannot write to this repo. record.py checks the file before using it.
"""

import sys
from datetime import datetime, timedelta, timezone

import pandas as pd

from nocap.catalog import current_season, runs_on
from nocap.cbb import community, data
from nocap.cbb.models import OFF_SEASON
from nocap.engine.record import AHEAD

FILE = "contributed.csv"


def main(action):
    now = datetime.now(timezone.utc)
    if now.month in OFF_SEASON:
        return print("No games this month.")
    season = current_season("cbb", now)
    history, listed = data.load(range(data.FIRST_SEASON, season + 1)), data.read_schedule(season)
    if action == "download":
        return
    starts = pd.to_datetime(listed["startDate"], utc=True)
    # A day more than the record needs, because the job that uses this starts later.
    soon = listed[(listed["status"] == "scheduled") & starts.between(now, now + AHEAD + timedelta(days=1))]
    rows = []
    for name in community.names() if len(soon) else ():
        card = community.card(name)
        if not card or not runs_on(card["id"], now.date()):  # only a tested model has earned a row
            continue
        try:
            answers = community.upcoming(name, season, *history)(soon)
        except Exception as error:  # one broken model must not stop the rest
            # Name the kind of error only: its message could hold raw data, and this log is public.
            print(f"::warning::{name} made no predictions: {type(error).__name__}")
            continue
        rows += [(card["id"], game, *answer) for game, answer in zip(soon["id"], answers)]
    pd.DataFrame(rows, columns=["model", "game_id", "p", "low", "high"]).to_csv(FILE, index=False)
    print(f"{len(rows)} predictions.")


if __name__ == "__main__":
    main(sys.argv[1])
