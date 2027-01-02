"""The backup and its restore, with the bucket and the archive held in memory."""

import json
import lzma
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import archive
import backup
import drill

NOW = datetime(2027, 1, 3, 6, tzinfo=timezone.utc)


def name(file, content, time="2027-01-01T000000Z"):
    return f"nhl/{file}@{time}@{archive.hash_of(content)}.xz"


@pytest.fixture
def cloud(monkeypatch):
    """(bucket, archive, names copied), each a plain container."""
    bucket, inputs, copied = {}, {name("a.json", b"one"): lzma.compress(b"one"), name("b.json", b"two"): lzma.compress(b"two")}, []

    def call(path, body, kind="", method="POST"):
        copied.append(path.split("/", 2)[2].replace("%40", "@"))
        return inputs[copied[-1]]

    def put(key, content):
        bucket[key] = content
        return {"size": len(content), "sha256": backup.sha256(content)}

    monkeypatch.setattr(archive, "call", call)
    monkeypatch.setattr(archive, "ask", lambda url, body: b'{"public.feedback": [{"id": 1}]}')
    monkeypatch.setattr(backup, "archived", lambda: {key: len(value) for key, value in inputs.items()})
    monkeypatch.setattr(backup, "bundle", lambda: b"code")
    monkeypatch.setattr(backup, "put", put)
    monkeypatch.setattr(backup, "get", bucket.__getitem__)
    monkeypatch.setattr(backup, "sizes", lambda: {key: len(value) for key, value in bucket.items()})
    return bucket, inputs, copied


def test_it_copies_each_input_once_and_restores_everything(cloud, tmp_path):
    bucket, inputs, copied = cloud
    backup.save(NOW)
    assert sorted(copied) == sorted(inputs)
    new = name("a.json", b"three", "2027-01-03T000000Z")
    inputs[new] = lzma.compress(b"three")
    backup.save(NOW.replace(hour=12))
    assert copied[2:] == [new]
    assert json.loads(bucket["latest.json"])["files"] == 5

    backup.restore(tmp_path)
    assert json.loads((tmp_path / "tables.json").read_text()) == {"public.feedback": [{"id": 1}]}
    assert {p.name for p in (tmp_path / "inputs" / "nhl").iterdir()} == {n.split("/")[1] for n in inputs}


def test_a_lost_file_is_copied_again_and_a_removed_input_is_kept(cloud):
    bucket, inputs, copied = cloud
    backup.save(NOW)
    first, second = sorted(inputs)
    del bucket[f"inputs/{first}"]
    del inputs[second]
    backup.save(NOW.replace(hour=12))
    assert copied[2:] == [first]
    assert f"inputs/{second}" in bucket and json.loads(bucket["latest.json"])["files"] == 4


def test_a_damaged_input_or_an_empty_archive_is_not_a_backup(cloud):
    bucket, inputs, _ = cloud
    inputs[min(inputs)] = lzma.compress(b"something else")
    with pytest.raises(ValueError, match="damaged"):
        backup.save(NOW)
    inputs.clear()
    with pytest.raises(SystemExit, match="not a backup"):
        backup.save(NOW)
    assert "latest.json" not in bucket


def test_a_backup_that_lacks_a_file_is_not_called_complete(cloud, monkeypatch):
    bucket, _, _ = cloud
    monkeypatch.setattr(backup, "sizes", lambda: {})
    with pytest.raises(SystemExit, match="missing or have the wrong size"):
        backup.save(NOW)
    assert "latest.json" not in bucket


def test_restore_notices_damage(cloud, tmp_path):
    bucket, _, _ = cloud
    backup.save(NOW)
    bucket[next(key for key in bucket if key.startswith("inputs/"))] = b"damaged"
    with pytest.raises(SystemExit, match="1 of 4 files are damaged"):
        backup.restore(tmp_path)


def test_the_replay_gets_the_inputs_as_they_were_then(tmp_path):
    folder = tmp_path / "inputs" / "nhl"
    folder.mkdir(parents=True)
    for content, time in ((b"old", "2027-01-01T000000Z"), (b"new", "2027-01-02T000000Z"), (b"too late", "2027-01-04T000000Z")):
        (folder / name("a.json", content, time).split("/")[1]).write_bytes(lzma.compress(content))
    drill.bring_back(tmp_path, tmp_path / "raw", "nhl", NOW)
    assert (tmp_path / "raw" / "a.json").read_bytes() == b"new"
