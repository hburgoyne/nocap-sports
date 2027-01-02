"""Copy everything we could not make again to a private, versioned bucket on AWS, and bring it back.

    python scripts/backup.py save               # needs SUPABASE_SECRET_KEY, and a copy of the repository with every branch
    python scripts/backup.py restore backup/    # needs only AWS

Needs BACKUP_BUCKET and a sign-in to AWS, which .github/workflows/backup.yml gets for an hour.

    inputs/...                 every file of the private archive. They never change, so each is copied once
    days/<time>/tables.json    every row of our database tables
    days/<time>/code.bundle    the code, the live record, and the ratings: git branches main, record, and ratings
    days/<time>/manifest.json  the size and hash of every file above
    latest.json                when the last backup was checked and complete. AWS warns us if it gets old

Prints totals only, because the logs are public. See docs/backups.md.
"""

import base64
import hashlib
import json
import os
import subprocess
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import archive

LATEST = "latest.json"
BRANCHES = ("main", "record", "ratings")
TABLES = archive.URL.replace("storage/v1/object", "rest/v1/rpc/export_tables")


def store():
    import boto3  # here, so that the tests need no AWS library

    return boto3.client("s3"), os.environ["BACKUP_BUCKET"]


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def put(key, content):
    """Save one file. AWS refuses it if it arrives damaged."""
    s3, bucket = store()
    s3.put_object(Bucket=bucket, Key=key, Body=content, ChecksumSHA256=base64.b64encode(hashlib.sha256(content).digest()).decode())
    return {"size": len(content), "sha256": sha256(content)}


def get(key):
    s3, bucket = store()
    return s3.get_object(Bucket=bucket, Key=key)["Body"].read()


def sizes():
    """{key: size} of every file in the bucket."""
    s3, bucket = store()
    return {item["Key"]: item["Size"] for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket) for item in page.get("Contents", [])}


def archived(folder=""):
    """{full name: size} of every file in the private archive, in every folder."""
    found, offset = {}, 0
    while True:
        page = json.loads(archive.call(f"list/{archive.BUCKET}", json.dumps({
            "prefix": folder, "limit": archive.PAGE, "offset": offset, "sortBy": {"column": "name", "order": "asc"}}).encode()))
        for item in page:
            name = f"{folder}/{item['name']}".lstrip("/")
            found |= {name: item["metadata"]["size"]} if item.get("id") else archived(name)
        if len(page) < archive.PAGE:
            return found
        offset += archive.PAGE


def copy_input(name):
    """Copy one file, once it matches the hash in its name."""
    packed = archive.call(f"authenticated/{archive.BUCKET}/{urllib.parse.quote(name)}", None, method="GET")
    archive.check(packed, name)
    return put(f"inputs/{name}", packed)


def bundle(path="code.bundle"):
    """The three branches with their history, as one file that git can clone."""
    for branch in BRANCHES:
        subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/heads/{branch}"], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["git", "bundle", "create", "-q", path, *(f"refs/heads/{branch}" for branch in BRANCHES)], check=True)
    return Path(path).read_bytes()


def last_manifest(held):
    return json.loads(get(json.loads(get(LATEST))["manifest"]))["files"] if LATEST in held else {}


def save(now):
    held = sizes()
    before, listed = last_manifest(held), archived()
    if not listed:
        sys.exit("The archive lists no files, so this is not a backup.")
    same = {name for name, size in listed.items() if (key := f"inputs/{name}") in before and held.get(key) == size == before[key]["size"]}
    new = sorted(set(listed) - same)
    with ThreadPoolExecutor(8) as pool:
        copied = dict(zip(new, pool.map(copy_input, new)))
    # A file that has left the archive stays in the backup, and in the manifest.
    files = {key: about for key, about in before.items() if key.startswith("inputs/")} | {f"inputs/{name}": about for name, about in copied.items()}

    day = f"days/{now:%Y-%m-%dT%H%M%SZ}"
    tables = archive.ask(TABLES, b"{}")
    for name, content in {"tables.json": tables, "code.bundle": bundle()}.items():
        files[f"{day}/{name}"] = put(f"{day}/{name}", content)
    put(f"{day}/manifest.json", json.dumps({"made": now.isoformat(timespec="seconds"), "files": files}).encode())

    if wrong := problems(files, sizes(), listed):
        sys.exit("\n".join(wrong))
    total = sum(about["size"] for about in files.values())
    put(LATEST, json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "manifest": f"{day}/manifest.json",
                            "files": len(files), "bytes": total}).encode())
    print(f"Copied {len(copied)} new files. The backup holds {len(files)} files, {total / 1e6:.0f} MB, and {sum(map(len, json.loads(tables).values()))} table rows.")


def problems(files, held, listed):
    """What the bucket lacks, judged by the manifest and by the archive's own list."""
    wrong = [f"{n} files are missing or have the wrong size"] if (n := sum(held.get(key) != about["size"] for key, about in files.items())) else []
    return wrong + ([f"{n} files of the archive are not in the backup"] if (n := sum(f"inputs/{name}" not in files for name in listed)) else [])


def restore(to):
    """Bring back the last complete backup, and check every file against its hash."""
    files, to = json.loads(get(json.loads(get(LATEST))["manifest"]))["files"], Path(to)

    def one(item):
        key, about = item
        content = get(key)
        if sha256(content) != about["sha256"]:
            return 1
        path = to / ("/".join(key.split("/")[2:]) if key.startswith("days/") else key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return 0

    with ThreadPoolExecutor(8) as pool:
        damaged = sum(pool.map(one, files.items()))
    if damaged:
        sys.exit(f"{damaged} of {len(files)} files are damaged.")
    print(f"Restored {len(files)} files, {sum(about['size'] for about in files.values()) / 1e6:.0f} MB, and every one matches its hash.")


if __name__ == "__main__":
    if sys.argv[1:] == ["save"]:
        save(datetime.now(timezone.utc))
    elif len(sys.argv) == 3 and sys.argv[1] == "restore":
        restore(sys.argv[2])
    else:
        sys.exit(__doc__)
