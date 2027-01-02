"""NBA: predicting again just before each game."""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import pregame  # noqa: E402

from nocap.engine import record  # noqa: E402
from nocap.nba import data, injuries  # noqa: E402
from test_nba import published  # noqa: E402

NOW = datetime(2027, 1, 2, 0, 8, tzinfo=timezone.utc)  # 7:08 in the evening, Eastern
NAMES = {1: {"name": "Boston Celtics"}, 2: {"name": "New York Knicks"}}
PUBLISHED = {**published(), "results_through": "2027-01-01"}
MORNING = {"checked_at": "2027-01-01T16:00:00+00:00", "through": "2027-01-01", "out": {}}


def game(number, minutes, status="scheduled"):
    return {"id": number, "startDate": (NOW + timedelta(minutes=minutes)).isoformat(), "startTimeTbd": False, "status": status,
            "neutralSite": False, "homeTeam": "Boston Celtics", "awayTeam": "New York Knicks", "homePoints": 0, "awayPoints": 0}


@pytest.fixture
def run(monkeypatch, tmp_path):
    def go(games, rows, lineups=None, source="test", minutes=0):
        def announced(*_):
            if lineups is None:
                raise OSError
            return lineups

        monkeypatch.setattr(data, "read_days", lambda days, season: pd.DataFrame(games))
        monkeypatch.setattr(data, "team_names", lambda: NAMES | {3: {"name": "Brooklyn Nets"}} | {
            i: {"name": t["name"]} for i, t in enumerate(PUBLISHED["teams"], 10) if t["name"] not in ("Boston Celtics", "New York Knicks", "Brooklyn Nets")})
        monkeypatch.setattr(injuries, "download", lambda now, names: (rows, source))
        monkeypatch.setattr(injuries, "lineups", announced)
        monkeypatch.setattr(pregame, "load", lambda path: {"through": "2026-12-29", "players": [
            {"name": "Big Star", "team": "boston-celtics", "minutes": 35, "points": 3.0, "missed": 0}]})
        monkeypatch.setattr(data, "RAW", tmp_path / "raw")
        (tmp_path / "nba-ratings.json").write_text(json.dumps(PUBLISHED))
        injuries.write_current(MORNING)
        times = iter([NOW, NOW + timedelta(minutes=minutes)])  # when it starts, and when every source has answered
        pregame.main(tmp_path, tmp_path / "record", lambda: next(times))
        saved = list((tmp_path / "record").rglob("*.csv"))
        assert json.loads((tmp_path / "nba-ratings.json").read_text()) == PUBLISHED  # the public file never learns who is out
        return pd.read_csv(saved[0]) if saved else None, injuries.read_current()

    return go


def out(listed):
    return [p["name"] for players in listed["out"].values() for p in players]


STAR = ("Big Star", "boston-celtics", "out", "2027-01-05")


def test_each_game_is_checked_once_in_time_for_the_record():
    starts = pd.DataFrame([game(minutes, minutes) for minutes in range(0, 60)])
    found = list(pregame.about_to_start(starts, NOW)["id"]) + list(pregame.about_to_start(starts, NOW + timedelta(minutes=15))["id"])
    assert found == list(range(18, 48)) and pregame.FIRST > record.LEAD
    assert pregame.about_to_start(pd.DataFrame([game(1, 20, "in")]), NOW).empty


def test_nothing_happens_without_a_game(run):
    saved, listed = run([game(1, 120)], [STAR])
    assert saved is None and listed == MORNING


def test_a_late_scratch_counts(run):
    saved, listed = run([game(1, 22), game(2, 180)], [], {"boston-celtics": (["Someone"], ["Big Star"])})
    ours = saved[saved["model"] == "nba-team-ratings"].set_index("version")["home_win_probability"]
    assert set(saved["game_id"]) == {1} and ours["0.2.0"] < ours["0.1.0"] and out(listed) == ["Big Star"]
    assert listed["checked_at"] == NOW.isoformat()


def test_an_announced_starter_plays(run):
    assert out(run([game(1, 22)], [STAR], {"boston-celtics": (["Big Star"], [])})[1]) == []


def test_the_injury_list_is_enough_without_lineups(run):
    assert out(run([game(1, 22)], [STAR])[1]) == ["Big Star"]


def test_this_mornings_list_stays_if_no_source_answers(run):
    saved, listed = run([game(1, 22)], None, source=None)
    assert listed == MORNING and len(saved)


def test_a_slow_run_is_saved_with_the_time_it_finished(run):
    saved, listed = run([game(1, 18), game(2, 30)], [STAR], minutes=4)
    assert set(saved["game_id"]) == {2}  # the first game is now 14 minutes away, so its earlier prediction counts
    assert set(saved["saved_at"]) == {(NOW + timedelta(minutes=4)).isoformat()}
    assert listed["checked_at"] == NOW.isoformat() and out(listed) == ["Big Star"]


def test_a_run_that_ends_too_late_saves_no_prediction_but_still_shares_the_news(run):
    saved, listed = run([game(1, 18)], [STAR], minutes=4)
    assert saved is None and out(listed) == ["Big Star"]
