"""Predict NBA games again just before they start, with the latest injuries and announced starters.

    python scripts/pregame.py ratings/ record/

Both folders are copies of the branches with those names. It adds one file of
predictions to the record, and replaces the list of who is out that injury_list.py
fetched, for injury_list.py to save. It does nothing if no game is about to start.
A timer runs it every 15 minutes: see docs/pregame.md.
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from nocap.catalog import EASTERN, MODELS_DIR, load, slug
from nocap.engine import record
from nocap.nba import data, injuries, models, predictor

# The record counts only what is saved 15 minutes before the start, and saving takes a minute or
# two. This window is as long as the timer's gap, so that each game is checked once.
FIRST, LAST = timedelta(minutes=18), timedelta(minutes=33)


def main(ratings_folder, folder, clock=lambda: datetime.now(timezone.utc)):
    now = clock()
    path = Path(ratings_folder) / "nba-ratings.json"
    if now.month in models.OFF_SEASON or not path.exists():
        return print("No games this month.")
    ratings, day = injuries.join(json.loads(path.read_text()), injuries.read_current()), now.astimezone(EASTERN).date()
    games = data.read_days([day], ratings["season"])
    due = about_to_start(games, now)
    if due.empty:
        return print("No game is about to start.")
    ratings = refresh(ratings, now, day)
    # Asking every source can take minutes, so look at the clock again. A game that is now too close keeps its earlier prediction.
    done = clock()
    rows = record.predict_upcoming(due, {ratings["model"]: ratings}, models.BASELINE, done,
                                   estimate=predictor.estimate, plain=models.PLAIN_VERSION)
    again = rows["game_id"].nunique() if len(rows) else 0
    if again:
        runs = Path(folder) / "nba" / str(ratings["season"])
        runs.mkdir(parents=True, exist_ok=True)
        rows.to_csv(runs / f"{done:%Y-%m-%dT%H%M%SZ}.csv", index=False, float_format="%.5f")
    print(f"Predicted {again} games again.")
    if again < len(due):
        print(f"::warning::Too late for {len(due) - again} games, so their earlier prediction counts.")


def about_to_start(games, now):
    if games.empty:
        return games
    starts = pd.to_datetime(games["startDate"], utc=True)
    return games[(games["status"] == "scheduled") & ~games["startTimeTbd"].astype(bool) & (starts >= now + FIRST) & (starts < now + LAST)]


def refresh(ratings, now, day):
    """The ratings, with who is out as of now. If no list can be read, this morning's stays."""
    names = data.team_names()
    rows, source = injuries.download(now, names)
    if rows is None:
        print("::warning::No injury list, so this morning's stays.")
        return ratings
    try:
        announced = injuries.lineups(day, names)
    except Exception as error:  # the injury list alone is still news. Name the kind of error only, because this log is public
        print(f"::warning::No lineups: {type(error).__name__}")
        announced = {}
    rows = injuries.with_lineups(rows, announced, day)
    nothing_new = pd.DataFrame({"date": [], "home": [], "away": []})  # no game has finished since this morning's ratings
    players = load(MODELS_DIR / ratings["model"] / "players.json")
    found = injuries.team_facts(rows, players, nothing_new, names, ratings, now)
    # No game was counted here. With no earlier list, the counts are as old as our player stats.
    through = ratings.get("injuries_through", ratings["results_through"]) if "injuries_checked" in ratings else players["through"]
    listed = injuries.listing({slug(names[i]["name"]): about["out"] for i, about in found.items()}, through, now)
    injuries.write_current(listed)
    print(f"Injuries by {source}. Starters are confirmed for {sum(bool(starters) for starters, _ in announced.values())} teams today.")
    return injuries.join(ratings, listed)


if __name__ == "__main__":
    main(*sys.argv[1:])
