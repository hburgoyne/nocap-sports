"""Prove that a restored backup works: load its tables, and repeat past predictions from its files alone.

    python scripts/backup.py restore backup/
    python scripts/drill.py tables backup/     # needs DATABASE_URL, an empty Postgres
    python scripts/drill.py replay backup/

`replay` takes each league's last daily run that is at least two days old. It checks out the
code as it was then, brings back the inputs as they were then, sets the clock to then, and
turns the network off. The predictions must match the live record. Prints totals only.
"""

import csv
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import archive

from nocap.catalog import current_season

ROOT = Path(__file__).resolve().parents[1]
LEAGUES = ("nhl", "cbb", "cfb", "atp", "wta")  # those whose ratings come from archived files alone. The NFL's biggest file is archived only weekly
OLD = timedelta(days=2)
CLOSE = 0.00002  # the record keeps five decimals

# Runs inside the old code. Every script there asks the same clock.
THEN = """
import datetime as real, importlib, socket, sys
from pathlib import Path
when = real.datetime.fromisoformat(sys.argv[2])
class Clock(real.datetime):
    @classmethod
    def now(cls, tz=None):
        return when.astimezone(tz)
def offline(*_, **__):
    raise OSError("The replay may not use the network.")
socket.socket.connect = socket.create_connection = offline
import league, record
league.datetime = record.datetime = Clock
league.publish_ratings(sys.argv[1], Path("ratings"))
record.main(sys.argv[1], "ratings", "replayed")
"""

# What Supabase adds to Postgres and our migrations use.
SUPABASE = """
create role anon; create role authenticated; create role service_role;
create schema storage;
create table storage.buckets (id text, name text, public boolean, file_size_limit bigint);
"""


def psql(sql):
    done = subprocess.run(["psql", os.environ["DATABASE_URL"], "-v", "ON_ERROR_STOP=1", "-qAtX"], input=sql, text=True, capture_output=True)
    if done.returncode:  # its message could hold a row, and this log is public
        sys.exit("The database refused the restored tables.")
    return done.stdout


def tables(backup):
    """Load every row into a new database made by our migrations, and export it again. Both must be equal."""
    saved = json.loads((backup / "tables.json").read_text())
    psql(SUPABASE + "\n".join(path.read_text() for path in sorted((ROOT / "supabase" / "migrations").glob("*.sql"))))
    for table, rows in saved.items():
        text = json.dumps(rows).replace("'", "''")
        psql(f"set session_replication_role = replica; insert into {table} overriding system value select * from jsonb_populate_recordset(null::{table}, '{text}');")
    again = json.loads(psql("select public.export_tables();"))

    def every(tables):
        return {name: sorted(json.dumps(row, sort_keys=True) for row in rows) for name, rows in tables.items()}

    if every(again) != every(saved):
        sys.exit("The restored tables differ from the backup.")
    print(f"Loaded {len(saved)} tables and {sum(map(len, saved.values()))} rows, and every row matches.")


def bring_back(backup, to, folder, as_of):
    """The last copy of each file saved by `as_of`, as scripts/archive.py does from Supabase."""
    chosen = {}
    for path in sorted((backup / "inputs" / folder).glob("*.xz")):  # by name, then time
        name, time, _ = path.name.split("@")
        if datetime.strptime(time, archive.TIME).replace(tzinfo=timezone.utc) <= as_of:
            chosen[name] = path
    to.mkdir(parents=True)
    for name, path in chosen.items():
        (to / name).write_bytes(archive.check(path.read_bytes(), path.name))


def daily_run(record, league, before):
    """The last daily run of a league by then, or None. Each was added by a commit that names it."""
    log = subprocess.run(["git", "-C", record, "log", "--format=", "--name-only", "--diff-filter=A", f"--grep=^Daily record ({league})", "--", f"{league}/*.csv"],
                         check=True, text=True, capture_output=True).stdout.split()
    runs = {path: datetime.strptime(Path(path).stem, archive.TIME).replace(tzinfo=timezone.utc) for path in log}
    return max(((time, path) for path, time in runs.items() if time <= before), default=None)


def predictions(path):
    with open(path) as file:
        return {(row["game_id"], row["model"], row["version"]): float(row["home_win_probability"]) for row in csv.DictReader(file)}


def replay(backup, now):
    work = backup / "replay"
    shutil.rmtree(work, ignore_errors=True)
    for branch in ("main", "record"):
        subprocess.run(["git", "clone", "-q", "-b", branch, backup / "code.bundle", work / branch], check=True)
    games, failed = 0, []
    for league in LEAGUES:
        found = daily_run(work / "record", league, now - OLD)
        if not found:
            print(f"{league}: no run to replay.")
            continue
        when, path = found
        commit = subprocess.run(["git", "-C", work / "main", "rev-list", "-1", "--first-parent", f"--before={when.isoformat()}", "main"],
                                check=True, text=True, capture_output=True).stdout.strip()
        subprocess.run(["git", "-C", work / "main", "checkout", "-q", commit], check=True)
        code = work / league
        shutil.copytree(work / "main", code, ignore=shutil.ignore_patterns(".git"))
        for folder in archive.FOLDERS.get(league, [league]):
            bring_back(backup, code / "data" / "raw" / folder, folder, when)
        done = subprocess.run([sys.executable, "-c", THEN, league, when.isoformat()], cwd=code, capture_output=True, text=True,
                              env={"PATH": os.environ["PATH"], "PYTHONPATH": f"{code.resolve()}:{(code / 'scripts').resolve()}"})
        ours = code / "replayed" / league / str(current_season(league, when)) / Path(path).name
        if done.returncode or not ours.exists():
            failed.append(f"{league}: the run of {when:%Y-%m-%d} could not be repeated: {done.stderr.strip().splitlines()[-1].split(':')[0] if done.stderr.strip() else 'no predictions'}")
            continue
        was, now_is = predictions(work / "record" / path), predictions(ours)
        wrong = sum(abs(now_is.get(key, 9) - p) > CLOSE for key, p in was.items())
        print(f"{league}: {len(was) - wrong} of {len(was)} predictions of {when:%Y-%m-%d %H:%M} UTC came out the same.")
        games += len(was)
        if wrong:
            failed.append(f"{league}: {wrong} of {len(was)} predictions differ")
    if failed or not games:
        sys.exit("\n".join(failed) or "There was nothing to replay.")


if __name__ == "__main__":
    action, folder = sys.argv[1], Path(sys.argv[2])
    if action == "tables":
        tables(folder)
    elif action == "replay":
        replay(folder, datetime.now(timezone.utc))
    else:
        sys.exit(__doc__)
