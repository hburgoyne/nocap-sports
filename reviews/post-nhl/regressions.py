"""Proposed regression tests at f7c8d10. Run from the repository root with
python -m pytest -q reviews/post-nhl/regressions.py
They express desired behavior and are expected to fail before fixes.
"""
import json
import sys
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
import pandas as pd

sys.path[:0] = [str(Path.cwd() / folder) for folder in ("scripts", "tests")]
import test_nba_pregame as nba
import test_nfl as nfl
import league
from nocap.engine import record
from nocap.nfl.players import Players
from nocap.mlb import daily
from nocap.mlb.predictor import RATINGS
from nocap.cbb import data

def test_nba_slow_refresh_cannot_backdate(monkeypatch, tmp_path):
    start = nba.NOW
    class Clock(nba.datetime):
        current = start
        @classmethod
        def now(cls, tz=None):
            return cls.current
    def slow(ratings, *_):
        Clock.current += timedelta(minutes=4)
        return ratings
    monkeypatch.setattr(nba.pregame, "datetime", Clock)
    monkeypatch.setattr(nba.pregame, "refresh", slow)
    monkeypatch.setattr(nba.data, "read_days", lambda *_: pd.DataFrame([nba.game(1,18)]))
    (tmp_path / "nba-ratings.json").write_text(json.dumps(nba.RATED))
    nba.pregame.main(tmp_path, tmp_path / "record")
    for path in tmp_path.rglob("*.csv"):
        rows = pd.read_csv(path)
        assert (pd.to_datetime(rows.saved_at, utc=True) >= Clock.current).all()

def test_nfl_keep_reserve_when_another_team_reports_first():
    table, tables, games = nfl.season.__wrapped__()
    tables["injuries"][1].clear()
    tables["rosters"][1].extend([[2,"A","tackle","TackA","RES"], [3,"B","bad","QbB","ACT"]])
    players = Players(table, [2020])
    players.history(games.iloc[:2])
    assert "Big Tackle" in players.today("A",2020,3,{})["missing"]

def test_mlb_incomplete_final_does_not_change_team_strength():
    saved = json.loads(RATINGS.read_text())
    now = pd.Timestamp("2027-04-08T12:00Z")
    games = pd.DataFrame([dict(id=1, startDate="2027-04-07T17:00Z", startTimeTbd=False,
        status="final", homeTeamId="BOS", awayTeamId="NYA", homePoints=float("nan"), awayPoints=2)])
    actual = daily.current(saved, games, 2027, now)
    expected = daily.current(saved, games.iloc[:0], 2027, now)
    assert actual["runs"]["BOS"] == expected["runs"]["BOS"]

def test_cbb_publish_before_first_result(monkeypatch, tmp_path):
    now = pd.Timestamp("2026-11-01T12:00Z")
    games = pd.DataFrame([dict(season=2026, date=20260401, day=9587, home=1, away=2, at_home=1, margin=5)])
    listed = pd.DataFrame([dict(id=7, startDate="2026-11-02T17:00Z", startTimeTbd=False,
        neutralSite=False, status="scheduled", homeTeamId=1, awayTeamId=2,
        homeTeam="Duke",awayTeam="Virginia",homeConference="ACC",awayConference="ACC")])
    monkeypatch.setattr(data, "load", lambda *_: (games,{s:{1:"ACC",2:"ACC"} for s in [2026,2027]},{}))
    monkeypatch.setattr(data, "read_schedule", lambda *_: listed)
    with patch.object(league, "datetime") as clock:
        clock.now.return_value = now
        league.publish_ratings("cbb", tmp_path)
    assert (tmp_path / "cbb-roster-ratings.json").exists()

def test_changed_matchup_cannot_be_scored():
    saved = pd.DataFrame([dict(game_id=7, saved_at="2027-01-01T01:00Z", home="duke",away="virginia",
                               model="cbb-roster-ratings",version="0.1.0")])
    final = pd.DataFrame([dict(id=7,startDate="2027-01-02T01:00Z",homeTeam="Duke",awayTeam="Syracuse",
                               homePoints=80,awayPoints=70,status="final")])
    scored, missed = record.settle(saved, final)
    assert scored.empty and missed == 1
