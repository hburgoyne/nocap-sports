"""Runs the checks inside infra/watch.yml, which AWS runs each hour."""

import io
import json
import sys
import tarfile
import textwrap
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import health
import pregame

from nocap import feedback
from nocap.engine import predictor, record

CODE = (ROOT / "infra" / "watch.yml").read_text().split("ZipFile: |\n")[1].split("\n  MayStart:")[0]
NOW = datetime(2027, 1, 3, 1, 13, tzinfo=timezone.utc)
START = NOW - timedelta(hours=1)
HEADER = "saved_at,game_id,starts_at,home,away\n"


def iso(time):
    return time.isoformat()


@pytest.fixture
def watch():
    space = {"__name__": "watch"}
    exec(compile(textwrap.dedent(CODE), "watch", "exec"), space)
    return space


def answers(watch, monkeypatch, *, ratings=None, saved=None, health_age=10, **fixed):
    """Every league is well, except for what the test changes."""
    made = NOW - timedelta(hours=9)
    files = {
        "ratings": {f"{name}-ratings.json": json.dumps({"updated_at": iso(made), "upcoming": [], **(ratings or {}).get(name, {})}) for name in watch["PLAYING"]},
        "record": {f"{name}/summary.json": json.dumps({"updated_at": iso(made + timedelta(minutes=3))}) for name in watch["PLAYING"]} | (saved or {}),
    }

    def ask(url, body=None, **headers):
        for part, answer in fixed.items():
            if part in url:
                return answer
        if url == watch["HEALTH"]:
            return 200, json.dumps({"workflow_runs": [{"created_at": iso(NOW - timedelta(hours=health_age))}]}).encode()
        packed = io.BytesIO()
        with tarfile.open(fileobj=packed, mode="w:gz") as tar:
            for name, content in files[url.split("/")[-1]].items():
                info = tarfile.TarInfo(f"nocap-sports-x/{name}")
                info.size = len(content)
                tar.addfile(info, io.BytesIO(content.encode()))
        return 200, packed.getvalue()

    monkeypatch.setitem(watch, "ask", ask)


def test_it_follows_the_same_rules_as_the_rest_of_the_code(watch):
    assert watch["PLAYING"] == health.PLAYING
    assert (watch["LEAD"], watch["LAST"], watch["STALE"]) == (record.LEAD, pregame.LAST, predictor.STALE)
    assert watch["KEY"] == feedback.KEY and feedback.URL.startswith(watch["SUPABASE"])


def test_the_server(watch, monkeypatch):
    answers(watch, monkeypatch, mcp=(200, b'{"result": {"tools": [1]}}'))
    assert watch["problems"]("server", NOW) == []
    for bad in ((500, b""), (200, b'{"result": {"tools": []}}'), (200, b"<html>")):
        answers(watch, monkeypatch, mcp=bad)
        assert watch["problems"]("server", NOW)


def test_supabase_is_well_when_it_refuses_us_by_its_own_rules(watch, monkeypatch):
    refused, missing = (400, b'{"code":"23514"}'), (400, b'{"message":"Object not found"}')
    answers(watch, monkeypatch, rpc=refused, storage=missing)
    assert watch["problems"]("supabase", NOW) == []
    answers(watch, monkeypatch, rpc=(503, b""), storage=missing)
    assert watch["problems"]("supabase", NOW) == ["the database answered 503"]
    answers(watch, monkeypatch, rpc=refused, storage=(544, b"timeout"))
    assert watch["problems"]("supabase", NOW) == ["the storage answered 544"]


def saved_before(*minutes):
    return {"nba/2027/x.csv": HEADER + "".join(f"{iso(START - timedelta(minutes=m))},{i},{iso(START)},home-{i},away-{i}\n" for i, m in enumerate(minutes))}


@pytest.mark.parametrize("minutes, missed", [((20, 20), 0), ((20, 300), 1), ((20, 20, 300), 0), ((300,), 1), ((5,), 1), ((), 0)])
def test_pregame_fails_if_half_or_more_were_missed(watch, monkeypatch, minutes, missed):
    answers(watch, monkeypatch, saved=saved_before(*minutes))
    assert len(watch["problems"]("pregame", NOW)) == missed


def test_pregame_notices_a_game_that_was_never_saved_and_ignores_the_summer(watch, monkeypatch):
    game = {"home": "a", "away": "b", "starts_at": iso(START), "time_set": True}
    answers(watch, monkeypatch, ratings={"nba": {"upcoming": [game]}})
    assert watch["problems"]("pregame", NOW)
    assert watch["problems"]("pregame", NOW.replace(month=8)) == []


def test_data(watch, monkeypatch):
    answers(watch, monkeypatch)
    assert watch["problems"]("data", NOW) == []

    answers(watch, monkeypatch, health_age=37)
    assert "health check" in watch["problems"]("data", NOW)[0]

    old = iso(NOW - timedelta(hours=41))
    answers(watch, monkeypatch, ratings={"nhl": {"updated_at": old}, "mlb": {"updated_at": old}})
    assert watch["problems"]("data", NOW) == ["nhl: no ratings from the last 40 hours"]  # baseball does not play in January

    answers(watch, monkeypatch, ratings={"nba": {"updated_at": iso(NOW - timedelta(hours=2))}})
    assert watch["problems"]("data", NOW) == ["nba: the live record is older than the ratings"]

    near = {"nfl": {"upcoming": [{"starts_at": iso(NOW + timedelta(hours=20))}]}}
    answers(watch, monkeypatch, ratings=near)
    assert watch["problems"]("data", NOW) == ["nfl: no new prediction, and 1 games are near"]
    answers(watch, monkeypatch, ratings=near, saved={"nfl/2026/2027-01-02T170000Z.csv": ""})
    assert watch["problems"]("data", NOW) == []


def test_backup(watch, monkeypatch):
    for hours, fine in ((23, True), (25, False)):
        monkeypatch.setitem(watch, "last_backup", lambda hours=hours: {"checked_at": iso(NOW - timedelta(hours=hours))})
        assert (watch["problems"]("backup", NOW) == []) == fine


def test_it_checks_twice_and_prints_the_number_that_the_alarms_count(watch, monkeypatch, capsys):
    results = iter([["down"], [], ["down"], ["down"]])
    monkeypatch.setitem(watch, "problems", lambda check, now: next(results))
    for passed in (1, 0):
        watch["handler"]({"check": "server"}, None, wait=0)
        line = json.loads(capsys.readouterr().out.splitlines()[-1])
        assert (line["Check"], line["Passed"]) == ("server", passed)


def test_github_being_silent_fails_only_the_checks_that_read_it(watch, monkeypatch):
    answers(watch, monkeypatch, github=(503, b""), mcp=(200, b'{"result": {"tools": [1]}}'))
    assert watch["problems"]("server", NOW) == []
    assert watch["problems"]("pregame", NOW) and watch["problems"]("data", NOW)
