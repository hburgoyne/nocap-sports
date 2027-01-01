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


@pytest.mark.parametrize("backup, file", [("DunkAPI", "injuries-dunkapi.json"), ("Realtime Sports API", "injuries-realtime-sports.json")])
def test_a_restored_day_says_which_injury_list_counted(bucket, monkeypatch, tmp_path, backup, file):
    from nocap.nba import data, injuries

    monkeypatch.setattr(data, "RAW", archive.RAW / "nba")

    def source(name, file, works=True):
        def read(day, names):
            if not works:
                raise OSError
            injuries._save(file, [name])
            return [name]
        return read

    monkeypatch.setattr(injuries, "SOURCES", {"BALLDONTLIE": source("BALLDONTLIE", "injuries-today.json")})
    injuries.download(NOW, {})
    archive.save("nba", NOW)
    monkeypatch.setattr(injuries, "SOURCES", {"BALLDONTLIE": source("", "", works=False), backup: source(backup, file)})
    injuries.download(NOW + DAY, {})
    archive.save("nba", NOW + DAY)
    for day, name, used in ((NOW, "BALLDONTLIE", "injuries-today.json"), (NOW + DAY, backup, file)):
        archive.restore("nba", tmp_path / name, day)
        found = {path.name: json.loads(path.read_text()) for path in (tmp_path / name / "nba").iterdir()}
        assert found["injuries-used.json"]["source"] == name and found[used] == [name]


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


def test_our_copy_stands_in_when_the_nhl_source_fails(bucket, monkeypatch, tmp_path):
    from nocap.nhl import data

    folder = archive.RAW / "nhl"
    folder.mkdir()
    for name, value in {"RAW": folder, "BACKUP": folder / "backup-scores.json", "COPIES": tmp_path / "copies.json", "FIRST_SEASON": 2026}.items():
        monkeypatch.setattr(data, name, value)
    team = {"home_team": {"full_name": "Boston Bruins"}, "away_team": {"full_name": "Utah Mammoth"}, "venue": "Home", "postseason": False}
    games = [{"id": 1, "game_date": "2027-01-08", "start_time_utc": "2027-01-09T00:00:00Z", "status_state": "scheduled", "home_score": 0, "away_score": 0} | team]
    for name in ("2026.json", "2027.json"):
        (folder / name).write_text(json.dumps(games))
    (folder / "backup-scores.json").write_text("{}")
    archive.save("nhl", NOW - DAY)
    for path in folder.glob("*"):
        path.unlink()

    answers = {"The Odds API"}
    monkeypatch.setattr(data, "refresh", lambda season, now, **_: answers)
    archive.fill_nhl(NOW)
    assert sorted(p.name for p in folder.glob("*")) == ["2026.json", "2027.json", "backup-scores.json"]
    assert json.loads(data.COPIES.read_text()).startswith("2027-01-09")
    answers.add("Puck API")
    monkeypatch.setattr(data, "use_puck", lambda season: used.append(season))
    used = []
    archive.fill_nhl(NOW)
    assert used == [2027] and not data.COPIES.exists()  # a full replacement needs no warning
    answers.add("BALLDONTLIE")
    archive.fill_nhl(NOW)
    assert used == [2027]


def test_trouble_in_the_archive_does_not_stop_the_scores(bucket, monkeypatch, tmp_path):
    from nocap.nhl import data

    folder = archive.RAW / "nhl"
    folder.mkdir()
    for name, value in {"RAW": folder, "BACKUP": folder / "backup-scores.json", "COPIES": tmp_path / "copies.json", "FIRST_SEASON": 2027}.items():
        monkeypatch.setattr(data, name, value)
    score = {"start": "2026-12-31T00:00:00Z", "home": "boston-bruins", "away": "utah-mammoth", "home_points": 4, "away_points": 3}
    team = {"home_team": {"full_name": "Boston Bruins"}, "away_team": {"full_name": "Utah Mammoth"}, "venue": "Home", "postseason": False}
    games = [{"id": 1, "game_date": "2026-12-30", "start_time_utc": score["start"], "status_state": "scheduled", "home_score": 0, "away_score": 0} | team]

    def dead(*_, **__):
        raise OSError

    monkeypatch.setattr(data.balldontlie, "fetch_season", lambda *_: games)
    monkeypatch.setattr(data.puckapi, "games", dead)
    monkeypatch.setattr(data.oddsapi, "final_scores", lambda league: {"old": score | {"start": "2026-12-24T00:00:00Z"}})
    archive.fill_nhl(NOW - 6 * DAY)
    archive.save("nhl", NOW - 6 * DAY)

    for days, broken in enumerate(("saved", "unpack")):  # it cannot list its files, or cannot return one
        for path in folder.glob("*"):
            path.unlink()
        monkeypatch.setattr(data.oddsapi, "final_scores", lambda league: {broken: score})
        with monkeypatch.context() as patch:
            patch.setattr(archive, broken, dead)
            archive.fill_nhl(NOW + days * DAY)
        assert data.read_schedule(2027)["status"].tolist() == ["final"]  # today's scores still count
        assert not data.BACKUP.exists()  # a short file must not stand in for the long one
        archive.save("nhl", NOW + days * DAY)
    for path in folder.glob("*"):
        path.unlink()
    monkeypatch.setattr(data.oddsapi, "final_scores", lambda league: {"new": score})
    archive.fill_nhl(NOW + 2 * DAY)
    assert set(data.odds_scores()) == {"old", "saved", "unpack", "new"}  # everything is together again
