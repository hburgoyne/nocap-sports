"""Fail if the ratings, the live record, or the archive of inputs is missing something, so that GitHub tells us.

    python scripts/health.py ratings/ record/

Both folders are copies of the branches with those names. The jobs report their
own failures. This catches the ones that never ran, or that finished and left
something out. To do so it scores the record again from the archive's files, so
it needs SUPABASE_SECRET_KEY. It asks no data source. It prints totals only,
because the logs are public. check_server.py checks the server.
"""

import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import archive
import injury_list
import pandas as pd
import tennis
from league import parts
from pregame import LAST

from nocap.catalog import TENNIS, current_season, primary, runs_on, statuses
from nocap.engine import record
from nocap.engine.predictor import STALE
from nocap.engine.record import AHEAD, LEAD
from nocap.engine.schedule import CALLED_OFF, decided
from nocap.mlb import daily

# The months when each league plays all month, every year.
PLAYING = {"atp": set(range(1, 11)), "wta": set(range(1, 11)), "cbb": {11, 12, 1, 2, 3}, "cfb": {9, 10, 11, 12}, "mlb": {5, 6, 7, 8, 9}, "nba": {11, 12, 1, 2, 3, 4, 5},
           "nfl": {10, 11, 12, 1}, "nhl": {11, 12, 1, 2, 3, 4, 5}}
RUNNING = timedelta(minutes=30)  # a job this recent may still be saving the rest
FULL = 800_000_000  # bytes. The archive's plan holds 1 GB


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
    """Whether half or more of the past day's NBA games were not predicted again just before they started, and in time to count."""
    files = sorted((Path(folder) / "nba" / str(current_season("nba", now))).glob("*.csv"))
    if not files:
        return []
    saved = pd.concat(pd.read_csv(path, usecols=["saved_at", "game_id", "starts_at"]) for path in files)
    saved = saved.assign(starts=pd.to_datetime(saved["starts_at"], utc=True), lead=pd.to_datetime(saved["starts_at"], utc=True) - pd.to_datetime(saved["saved_at"], utc=True))
    past = saved[saved["starts"].between(now - timedelta(days=1), now)]
    games, again = past["game_id"].nunique(), past[past["lead"].between(LEAD, LAST)]["game_id"].nunique()
    if 2 * again > games or not games:
        return []
    return [f"nba: {games - again} of the past day's {games} games were not predicted again just before they started, and in time to count. "
            "Look at the NBA pregame workflow. If it has not run, the AWS timer or its GitHub token has stopped: see docs/pregame.md."]


def record_problems(league, ratings, folder, schedule):
    """What the live record lacks, judged by the schedule that the ratings were made from."""
    made, lead = datetime.fromisoformat(ratings["updated_at"]), tennis.LEAD if league in TENNIS else LEAD
    starts = pd.to_datetime(schedule["startDate"], utc=True)
    # The record is made some minutes after the ratings, so leave out games about to start.
    due = set(schedule[(schedule["status"] == "scheduled") & starts.between(made + lead + timedelta(hours=1), made + AHEAD)]["id"])
    files = sorted((Path(folder) / league / str(ratings["season"])).glob("*.csv"))
    if not files:
        return [f"no predictions are saved, and {len(due)} games start within two days"] if due else []
    saved, problems = pd.concat(map(pd.read_csv, files), ignore_index=True), []
    new = saved[pd.to_datetime(saved["saved_at"], utc=True) >= made]
    for model in statuses():
        if model.startswith(f"{league}-") and runs_on(model, made.date()) and (without := due - set(new[new["model"] == model]["game_id"])):
            problems.append(f"{model} has no new prediction for {len(without)} of the {len(due)} games in the next two days")
    p, ranged = new["home_win_probability"], new["low_80"].notna() & new["high_80"].notna()
    bad = ~p.between(0, 1, inclusive="neither") | (ranged & ~((new["low_80"] <= p) & (p <= new["high_80"]))) | (~ranged & (new["model"] == primary(league)))
    if bad.any():
        problems.append(f"{bad.sum()} new predictions have an impossible or missing number")

    recent = schedule[starts.between(made - timedelta(days=2), made)]
    counts, missed = record.settle(saved, recent, lead)
    # A tennis draw is often known too late for a daily job, so there only a total loss is news.
    if missed and (league not in TENNIS or counts.empty):
        why = record.reasons(saved, recent, counts, lead)["missed_because"]
        problems.append(f"{missed} games of the last two days finished with no prediction that counts ({', '.join(f'{n} {reason}' for reason, n in why.items() if n)})")

    # By the start now listed, because a game can move. In tennis, players withdraw and the match is gone.
    planned = pd.to_datetime(saved.drop_duplicates("game_id", keep="last").set_index("game_id")["starts_at"], utc=True)
    listed = starts.set_axis(schedule["id"]).groupby(level=0).last()
    planned = planned[planned.index.isin(listed.index)] if league in TENNIS else planned
    planned = listed.reindex(planned.index).fillna(planned)
    settled = {*decided(schedule)["id"], *schedule[schedule["status"].isin(CALLED_OFF)]["id"]}
    waiting = planned[planned.between(made - timedelta(days=4), made - timedelta(hours=36)) & ~planned.index.isin(settled)]
    if len(waiting):
        problems.append(f"{len(waiting)} games that we predicted started over 36 hours before the last update and have no result, or are no longer listed")
    return problems


def archive_problems(league, ratings, folder, schedule):
    """Whether the archive's files give the same score for our predictions as the daily job's did."""
    lead = tennis.LEAD if league in TENNIS else LEAD
    files, path = sorted((Path(folder) / league / str(ratings["season"])).glob("*.csv")), Path(folder) / league / "summary.json"
    if not files:
        return []
    summary = json.loads(path.read_text())
    if datetime.fromisoformat(summary["updated_at"]) < datetime.fromisoformat(ratings["updated_at"]):
        return ["the live record was not updated after the ratings were"]
    counts, missed = record.settle(pd.concat(map(pd.read_csv, files), ignore_index=True), schedule, lead)
    ours, theirs = (counts["game_id"].nunique(), missed), (summary["games_scored"], summary["games_missed"])
    return [] if ours == theirs else [
        f"the archive's files give {ours[0]} games scored and {ours[1]} missed, but the record says {theirs[0]} and {theirs[1]}, so the archive may lack today's files"]


def injuries_not_kept(ratings, listed, now):
    """Whether the live server's NBA injury list is older than the ratings, or is not in the archive. Pregame runs save theirs too."""
    checked = listed.get("checked_at")
    if not checked or datetime.fromisoformat(checked) < datetime.fromisoformat(ratings["updated_at"]):
        return [f"the live server's injury list is from {checked or 'never'}, older than the ratings"]
    if "out" not in listed or now - datetime.fromisoformat(checked) < RUNNING:
        return []
    archive.restore("nba", archive.RAW, now, lambda name: name == "injuries-used.json")
    path = archive.RAW / "nba" / "injuries-used.json"
    kept = json.loads(path.read_text())["checked"] if path.exists() else None
    return [] if kept and datetime.fromisoformat(kept) >= datetime.fromisoformat(checked) else [
        f"the injury list of {checked} is in use but not in the archive, which has {kept or 'none'}"]


def check_league(league, ratings, folder, now):
    """Everything that is wrong with one league's record and archive."""
    made, season = datetime.fromisoformat(ratings["updated_at"]), ratings["season"]
    if season != current_season(league, now) or now - made > STALE:
        return []  # old_ratings reports it, if it matters
    if now - made < RUNNING:
        return print(f"{league}: updated minutes ago, so its record and archive were not checked.") or []
    # Later copies could hold results that this record has not seen yet.
    names = archive.FOLDERS.get(league, [league])[0]
    archive.restore(names, archive.RAW, made + timedelta(hours=3), lambda name: str(season) in name or not re.search(r"\d{4}", name))
    read = daily.read_schedule if league == "mlb" else parts(league)[0].read_schedule
    schedule = read(season)
    return record_problems(league, ratings, folder, schedule) + archive_problems(league, ratings, folder, schedule) + (
        injuries_not_kept(ratings, injury_list.fetch(), now) if league == "nba" else [])


def record_and_archive(ratings_folder, folder, now):
    problems = []
    for league in PLAYING:
        path = Path(ratings_folder) / f"{league}-ratings.json"
        if now.month in parts(league)[1].OFF_SEASON or not path.exists():
            continue
        try:
            found = check_league(league, json.loads(path.read_text()), folder, now)
        except Exception as error:  # name only the kind of error, because its message could hold raw data
            found = [f"its record and archive could not be checked: {type(error).__name__}"]
        problems += [f"{league}: {problem}. Look at the Daily ratings workflow." for problem in found]
    return problems


def archive_size():
    """Whether the archive is nearly full. Once it is, nothing more is saved."""
    folders = {name for league in PLAYING for name in archive.FOLDERS.get(league, [league])} | {"tennis-challenger"}
    total = sum(size for folder in folders for copies in archive.saved(folder).values() for _, _, size, _ in copies)
    print(f"The archive holds {total / 1e6:.0f} MB of 1,000.")
    return [f"archive: it holds {total / 1e6:.0f} MB of its 1,000. Make room, or move to a bigger plan, before it is full."] if total > FULL else []


def main(ratings, record_folder):
    if not os.environ.get("SUPABASE_SECRET_KEY"):
        sys.exit("Set SUPABASE_SECRET_KEY first.")
    now = datetime.now(timezone.utc)
    if problems := old_ratings(ratings, now) + no_pregame(record_folder, now) + record_and_archive(ratings, record_folder, now) + archive_size():
        sys.exit("\n".join(problems))
    print("The ratings, the pregame updates, the live record, and the archive are complete.")


if __name__ == "__main__":
    main(*sys.argv[1:])
