import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import archive  # noqa: E402

NOW = datetime(2027, 1, 10, 9, tzinfo=timezone.utc)
DAY = timedelta(days=1)


@pytest.fixture
def bucket(monkeypatch, tmp_path):
    files = {}

    def call(path, body, kind=None, method="POST"):
        if path.startswith("list/"):
            query = json.loads(body)
            names = sorted(n for n in files if n.startswith(query["prefix"] + "/"))
            page = names[query["offset"]:query["offset"] + query["limit"]]
            return json.dumps([{"name": n.split("/", 1)[1], "metadata": {"size": len(files[n])}} for n in page]).encode()
        name = unquote(path).split(f"{archive.BUCKET}/", 1)[1]
        if method == "GET":
            return files[name]
        assert name not in files  # the archive never replaces a file
        files[name] = body

    monkeypatch.setattr(archive, "call", call)
    monkeypatch.setattr(archive, "RAW", tmp_path / "raw")
    monkeypatch.setattr(archive, "PAGE", 2)
    (tmp_path / "raw" / "nfl").mkdir(parents=True)
    return files


def write(name, text):
    (archive.RAW / "nfl" / name).write_text(text)


def test_saves_only_what_changed_and_restores_any_day(bucket, tmp_path):
    for name in ("games.csv", "injuries.csv", "rosters.csv"):
        write(name, "first")
    write("stats.partial", "half a download")
    archive.save("nfl", NOW)
    assert len(bucket) == 3
    archive.save("nfl", NOW + DAY)
    assert len(bucket) == 3
    write("injuries.csv", "second")
    archive.save("nfl", NOW + 2 * DAY)
    write("injuries.csv", "first")  # a source can take a change back
    archive.save("nfl", NOW + 3 * DAY)
    assert len(bucket) == 5

    def injuries(day):
        archive.restore("nfl", tmp_path / "out", day)
        return (tmp_path / "out" / "nfl" / "injuries.csv").read_text()

    assert [injuries(NOW + n * DAY) for n in (1, 2, 3)] == ["first", "second", "first"]
    assert (tmp_path / "out" / "nfl" / "games.csv").read_text() == "first"


def test_big_files_are_saved_weekly(bucket, monkeypatch):
    monkeypatch.setattr(archive, "BIG", 3)
    for day in range(8):
        write("depth.csv", f"day {day}")
        archive.save("nfl", NOW + day * DAY)
    assert len(bucket) == 2


def test_a_damaged_file_is_caught(bucket, tmp_path):
    write("games.csv", "first")
    archive.save("nfl", NOW)
    bucket[next(iter(bucket))] = archive.lzma.compress(b"other")
    with pytest.raises(ValueError, match="damaged"):
        archive.restore("nfl", tmp_path / "out", NOW)



def test_our_copy_stands_in_for_an_nfl_file_that_fails(bucket, monkeypatch, tmp_path):
    from nocap.nfl import data

    monkeypatch.setattr(data, "RAW", archive.RAW / "nfl")
    monkeypatch.setattr(data, "COPIES", tmp_path / "copies.json")
    write("injuries-2026.csv", "yesterday")
    archive.save("nfl", NOW - DAY)
    (archive.RAW / "nfl" / "injuries-2026.csv").unlink()

    monkeypatch.setattr(data, "download", lambda season: ["injuries-2026.csv", "depth-2026.csv"])
    archive.fill(NOW)
    assert (archive.RAW / "nfl" / "injuries-2026.csv").read_text() == "yesterday"
    assert json.loads(data.COPIES.read_text()) == {"injuries-2026.csv": "2027-01-09T09:00:00+00:00"}
    assert not (archive.RAW / "nfl" / "depth-2026.csv").exists()  # we never had one

    monkeypatch.setattr(data, "download", lambda season: [])
    archive.fill(NOW)
    assert not data.COPIES.exists()  # yesterday's trouble is over
