"""Keep a private copy of every file our models have read, and bring it back.

    python scripts/archive.py save nba                              # save what changed in data/raw/nba
    python scripts/archive.py restore nba                           # bring back the latest copy of every file
    python scripts/archive.py restore nfl --as-of 2027-01-10T12:00Z # as it stood then
    python scripts/archive.py fill nfl                              # download today's files, and use our copy of any that fail
    python scripts/archive.py fill nhl                              # the same, and final scores from a backup source
    python scripts/archive.py fill cfb                              # past seasons only
    python scripts/archive.py fill atp                              # past matches from our copy, and today's from the source. Also wta
    python scripts/archive.py fetch mlb                             # download what the daily job does not

Needs SUPABASE_SECRET_KEY. The files go to the private `inputs` bucket, named
league/file@time@hash.xz. A saved file is never replaced: a changed one is saved
beside it. Prints totals only, because the logs are public.
"""

import argparse
import functools
import hashlib
import json
import lzma
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nocap.catalog import TENNIS, current_season
from nocap.engine import backup

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
URL = "https://gtcbcknepnygahribffn.supabase.co/storage/v1/object"
BUCKET = "inputs"
FOLDERS = {"atp": ["tennis"], "mlb": ["mlb", "retrosheet"], "wta": ["tennis"]}  # every other league has one folder, with its own name
BIG = 50_000_000  # bytes. A file this size is saved weekly. Only the NFL's depth charts are, and they date every row
TIME = "%Y-%m-%dT%H%M%SZ"
PAGE = 1000


def call(path, body, kind="application/json", method="POST"):
    return ask(f"{URL}/{path}", body, kind, method)


def ask(url, body, kind="application/json", method="POST"):
    request = urllib.request.Request(url, data=body, method=method, headers={
        "apikey": os.environ["SUPABASE_SECRET_KEY"], "Content-Type": kind, "User-Agent": "nocap-sports"})
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"The archive answered {error.code}: {error.read(300).decode(errors='replace')}") from error


def saved(folder):
    """{file name: [(time, hash, size, full name), ...]}, oldest first."""
    found, offset = {}, 0
    while True:
        page = json.loads(call(f"list/{BUCKET}", json.dumps({
            "prefix": folder, "limit": PAGE, "offset": offset, "sortBy": {"column": "name", "order": "asc"}}).encode()))
        for item in page:
            name, time, digest = item["name"].removesuffix(".xz").split("@")
            when = datetime.strptime(time, TIME).replace(tzinfo=timezone.utc)
            found.setdefault(name, []).append((when, digest, item["metadata"]["size"], f"{folder}/{item['name']}"))
        if len(page) < PAGE:
            return {name: sorted(copies) for name, copies in found.items()}
        offset += PAGE


def hash_of(content):
    return hashlib.sha256(content).hexdigest()[:16]


def save(folder, now):
    """Save each file that differs from its latest copy."""
    before = saved(folder)

    def one(path):
        content, last = path.read_bytes(), before.get(path.name, [None])[-1]
        if last and (last[1] == hash_of(content) or len(content) > BIG and now - last[0] < timedelta(days=6)):
            return 0
        packed = lzma.compress(content)
        call(f"{BUCKET}/{urllib.parse.quote(f'{folder}/{path.name}@{now:{TIME}}@{hash_of(content)}.xz')}", packed, "application/x-xz")
        return len(packed)

    paths = [p for p in sorted((RAW / folder).glob("*")) if p.is_file() and p.suffix != ".partial"]
    with ThreadPoolExecutor(4) as pool:
        sizes = [size for size in pool.map(one, paths) if size]
    total = sum(sizes) + sum(size for copies in before.values() for _, _, size, _ in copies)
    print(f"{folder}: saved {len(sizes)} of {len(paths)} files, {sum(sizes) / 1e6:.1f} MB. The archive holds {total / 1e6:.0f} MB.")


def restore(folder, to, as_of, wanted=lambda name: True):
    """Bring back the last copy of each wanted file saved by `as_of`, and check it against its hash."""
    chosen = {name: found[-1] for name, copies in saved(folder).items() if wanted(name) and (found := [c for c in copies if c[0] <= as_of])}

    def one(item):
        name, (_, digest, _, full) = item
        content = unpack(full, digest)
        path = to / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, chosen.items()))
    print(f"{folder}: restored {len(chosen)} files, and every one matches its hash.")


def fill(now):
    """Download the NFL's files, and bring back our last copy of any that will not come.

    Notes when each copy was saved, so that predictions can say so.
    """
    from nocap.nfl import data
    from nocap.nfl.models import OFF_SEASON

    data.COPIES.unlink(missing_ok=True)
    if now.month in OFF_SEASON:
        return print("No games this month.")
    failed = data.download(current_season("nfl", now))
    copies = saved("nfl") if failed else {}
    used = {name: copies[name][-1] for name in failed if name in copies}
    for name, (_, digest, _, full) in used.items():
        (RAW / "nfl" / name).write_bytes(unpack(full, digest))
    if used:
        data.COPIES.write_text(json.dumps({name: when.isoformat() for name, (when, *_) in used.items()}))
        print(f"::warning::Used our own copy of {', '.join(used)}.")
    if rest := [name for name in failed if name not in used]:
        print(f"Not available, and we have no copy: {', '.join(rest)}.")


def fill_nhl(now):
    """Bring back our copies of past seasons, and refresh this one.

    If BALLDONTLIE fails, Puck API replaces it. If both do, our last copy stands in.
    """
    from nocap.nhl import data
    from nocap.nhl.models import OFF_SEASON

    data.COPIES.unlink(missing_ok=True)
    if now.month in OFF_SEASON:
        return print("No games this month.")
    season, unread = current_season("nhl", now), set()
    data.RAW.mkdir(parents=True, exist_ok=True)
    # Recent scores can be had for three days only, so trouble here must not stop us from asking for them.
    try:
        copies = saved("nhl")
    except Exception as error:
        print(f"::warning::The archive did not answer: {type(error).__name__}")
        copies = {}
        unread.add(data.BACKUP.name)

    def bring(name):
        if name in copies:
            when, digest, _, full = copies[name][-1]
            try:
                (data.RAW / name).write_bytes(unpack(full, digest))
            except Exception as error:
                print(f"::warning::The archive did not return {name}: {type(error).__name__}")
                return unread.add(name)
            return when

    past = [f"{s}{kind}.json" for s in range(data.FIRST_SEASON, season) for kind in ("", "-puck")]
    scores = [name for name in copies if name.startswith(data.BACKUP.stem)]
    for name in [*scores, f"{season}-puck.json", *(name for name in past if not (data.RAW / name).exists())]:
        bring(name)
    answered = data.refresh(season, now, new_file=data.BACKUP.name in unread)
    if "BALLDONTLIE" not in answered:
        when = bring(f"{season}.json")
        if "Puck API" in answered:
            data.use_puck(season)
            print("Puck API replaced BALLDONTLIE.")
        elif when:
            data.COPIES.write_text(json.dumps(when.isoformat()))
            print(f"Used our own copy of the schedule, saved {when:%Y-%m-%d}.")
    games = data.read_schedule(season)
    print(f"{(games['status'] == 'final').sum()} finished games. We know only the score of {games['backup'].sum()}.")
    if undecided := (games["status"] == data.NO_SCORE).sum():
        print(f"::warning::{undecided} finished games have a tied or missing score in every source, so they are left out.")
    for name, scores in {"Puck API": data.puck_scores(season), "The Odds API": data.odds_scores()}.items():
        both, differ = backup.disagreements(games, scores)
        print(f"{name} has {both} of them, and {differ} differ.")
        if differ:
            print(f"::warning::{name} has a different final score or shots for {differ} games.")


def fill_cfb(now):
    """Bring back past college football seasons, because downloading them all again could be refused.

    This season's goes elsewhere, only to check that the fresh one is whole. Each August, last season is downloaded
    again too, in case our copy was saved before the final.
    """
    from nocap.cfb import data
    from nocap.cfb.models import OFF_SEASON

    if now.month in OFF_SEASON:
        return print("No games this month.")
    copies, past = saved("cfb"), range(data.FIRST_SEASON, current_season("cfb", now) - (now.month == 8))
    names = [name for season in past if (name := f"{season}.json") in copies]
    data.RAW.mkdir(parents=True, exist_ok=True)
    for name in names:
        _, digest, _, full = copies[name][-1]
        (data.RAW / name).write_bytes(unpack(full, digest))
    data.LAST.unlink(missing_ok=True)
    if current := copies.get(f"{current_season('cfb', now)}.json"):
        _, digest, _, full = current[-1]
        data.LAST.write_bytes(unpack(full, digest))
    print(f"Brought back {len(names)} past seasons.")


def fill_tennis(tour, now):
    """Bring back every match we have of one tour, then fetch the last weeks and the next days again.

    If no source answers, our copy stands in, and predictions say so.
    """
    from nocap.tennis import data

    note = data.RAW.parent / data.COPIES.format(tour)
    note.unlink(missing_ok=True)
    data.RAW.mkdir(parents=True, exist_ok=True)
    copies = {name: found[-1] for name, found in saved("tennis").items() if name.startswith(f"{tour}-")}
    for name, (_, digest, _, full) in copies.items():
        (data.RAW / name).write_bytes(unpack(full, digest))
    daily = [when for name, (when, *_) in copies.items() if name.count("-") == 2]
    try:
        if daily and now - max(daily) > timedelta(days=data.BACK - 5):  # too long ago for one update to cover
            season = current_season(tour, now)
            (data.RAW / f"{tour}-{season}.json").unlink(missing_ok=True)
            data.download(tour, [season])
        data.refresh(tour, now)
    except Exception as error:  # name only the kind of error, because this log is public
        when = max((when for when, *_ in copies.values()), default=now)
        note.write_text(json.dumps(f"{when:%Y-%m-%d}"))
        print(f"::warning::Used our own copy of the {tour} matches, saved {when:%Y-%m-%d}: {type(error).__name__}")


def unpack(full, digest):
    """One saved file, checked against its hash."""
    return check(call(f"authenticated/{BUCKET}/{urllib.parse.quote(full)}", None, method="GET"), full, digest)


def check(packed, full, digest=None):
    """What a saved file holds, if it matches its hash, which its name ends with."""
    content = lzma.decompress(packed)
    if hash_of(content) != (digest or full.removesuffix(".xz").split("@")[2]):
        raise ValueError(f"{full} is damaged.")
    return content


def fetch(league):
    """Download what our tests have used and the daily job does not: box scores, odds, and recruiting ratings."""
    import odds
    from nocap.cbb import data as cbb
    from nocap.cfb import data as cfb
    from nocap.mlb import data as mlb
    from nocap.nhl import data as nhl
    from nocap.tennis import data as tennis

    if league in TENNIS:  # about 30 credits a season, for both tours
        tennis.download(league, range(tennis.FIRST_SEASON, current_season(league, datetime.now(timezone.utc))))
    if league == "mlb":
        mlb.download()
    if league in odds.STUDY_FILES:
        odds.closing_file(league)
    if league == "nhl":
        nhl.download_everything()
    if league == "cfb":  # four calls a season for odds years, and two for the rest
        season = current_season("cfb", datetime.now(timezone.utc))
        cfb.download(range(cfb.FIRST_SEASON, season + 1))
        for past in range(odds.FIRST_CFB_ODDS, season):
            odds.cfb_lines_file(past)
    if league == "cbb":  # about 65 calls of the 1,000 a month
        for season in range(2019, 2027):
            odds.lines_file(season)
        for season in range(cbb.FIRST_SEASON + 1, 2024):
            path = cbb.RAW / f"{season}-recruits.json"
            if not path.exists():
                path.write_text(json.dumps(cbb._get("recruiting/players", year=season - 1)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=["save", "restore", "fetch", "fill"])
    parser.add_argument("league", choices=["atp", "cbb", "cfb", "mlb", "nba", "nfl", "nhl", "wta"])
    parser.add_argument("--as-of", type=datetime.fromisoformat, default=datetime.now(timezone.utc))
    parser.add_argument("--to", type=Path, default=RAW)
    args = parser.parse_args()
    if args.action == "fetch":
        fetch(args.league)
    elif not os.environ.get("SUPABASE_SECRET_KEY"):
        sys.exit("Set SUPABASE_SECRET_KEY first.")
    elif args.action == "fill":
        fills = {**{tour: functools.partial(fill_tennis, tour) for tour in TENNIS}, "cfb": fill_cfb, "nfl": fill, "nhl": fill_nhl}
        if args.league not in fills:
            parser.error(f"Only these have files to fill in: {', '.join(fills)}.")
        fills[args.league](datetime.now(timezone.utc))
    else:
        for folder in FOLDERS.get(args.league, [args.league]):
            if args.action == "save":
                save(folder, datetime.now(timezone.utc))
            else:
                restore(folder, args.to, args.as_of if args.as_of.tzinfo else args.as_of.replace(tzinfo=timezone.utc))
