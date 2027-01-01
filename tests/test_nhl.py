"""NHL: reading the source's games, moved teams, neutral sites, and learning from shots."""

import io
import json
from datetime import datetime, timezone

import pandas as pd
import pytest

from nocap import oddsapi
from nocap.catalog import slug
from nocap.engine import backtest, schedule
from nocap.engine.ratings import Settings
from nocap.nhl import data, predictor

NOW = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)


def game(number, day, goals=(3, 2), shots=(30, 30), state="final", home="Boston Bruins", away="Utah Mammoth", venue="Home Arena", **more):
    return {
        "id": number, "game_date": day, "start_time_utc": f"{day}T23:30:00.000Z", "status_state": state, "postseason": False,
        "venue": venue, "home_team": {"full_name": home}, "away_team": {"full_name": away},
        "home_score": goals[0], "away_score": goals[1], "home_sog": shots[0], "away_sog": shots[1],
    } | more


@pytest.fixture
def season(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "RAW", tmp_path)
    return lambda games, year=2027: (tmp_path / f"{year}.json").write_text(json.dumps(games))


def test_reads_the_source(season):
    usual = [game(i, f"2026-11-{i:02d}") for i in range(1, 5)]
    season([*usual, game(8, "2026-12-01", venue="A Stadium"), game(9, "2026-12-02", away="Utah Hockey Club"),
            game(10, "2026-12-30", (0, 0), (None, None), "scheduled")])
    table = data.read_schedule(2027)
    assert table.set_index("id")["neutralSite"].to_dict() == {1: False, 2: False, 3: False, 4: False, 8: True, 9: False, 10: False}
    assert set(table["awayTeam"]) == {"Utah Mammoth"}
    assert [g["starts_at"] for g in schedule.upcoming(table, NOW)] == ["2026-12-30T18:30:00-05:00"]
    assert len(schedule.finished(table, 2027)) == 6


def test_playoff_arenas_are_not_neutral_but_the_bubble_is(season):
    season([game(1, "2019-10-05"), game(2, "2020-08-05", postseason=True)], 2020)
    assert data.read_schedule(2020)["neutralSite"].tolist() == [True, True]
    season([game(1, "2027-04-20", postseason=True)])
    assert data.read_schedule(2027)["neutralSite"].tolist() == [False]


def test_learns_from_shots_but_scores_by_goals(season):
    season([game(1, "2026-11-01", (1, 2), (40, 20)), game(2, "2026-11-02", (1, 2), (None, None))])
    games, conferences, _ = data.load([2027])
    assert games["margin"].tolist() == [-1, -1] and games["home_win"].tolist() == [0, 0]
    assert games["learn"].tolist() == pytest.approx([0.6 * -1 + 0.4 * 0.09 * 20, -1])  # no shots, so goals only
    first = games.iloc[:1]
    _, ratings = backtest.rate(first, conferences, {}, Settings(noise=6, home=0, newcomer=1))
    _, plain = backtest.rate(first.drop(columns="learn"), conferences, {}, Settings(noise=6, home=0, newcomer=1))
    home = ratings.index["Boston Bruins"]
    assert ratings.rating[home] > 0 > plain.rating[home]  # outshot them, and lost


def test_every_nickname_is_a_team():
    teams = {i for ids in predictor.NICKNAMES.values() for i in ([ids] if isinstance(ids, str) else ids)}
    assert len(teams) == 32 and {slug(new) for new in data.MOVED.values()} <= teams
    assert pd.Series(list(teams)).map(slug).tolist() == list(teams)


SCORE = {"start": "2026-12-27T00:10:00Z", "home": "boston-bruins", "away": "utah-mammoth", "home_points": 4, "away_points": 3}


@pytest.fixture
def backup(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "BACKUP", tmp_path / "backup-scores.json")
    monkeypatch.setattr(data, "COPIES", tmp_path / "copies.json")
    return lambda *scores: data.BACKUP.write_text(json.dumps(dict(enumerate(scores))))


def test_the_backup_fills_only_what_is_missing(season, backup):
    stuck = dict(state="in_progress", goals=(1, 0), shots=(9, 9))
    season([game(1, "2026-12-20"), game(2, "2026-12-24"), game(3, "2026-12-26", **stuck), game(4, "2027-12-30", (0, 0), (None, None), "scheduled")])
    backup(SCORE, SCORE | {"start": "2026-12-20T23:30:00Z"}, SCORE | {"start": "2026-12-28T23:30:00Z"}, SCORE | {"home": "utah-mammoth", "away": "boston-bruins"})
    table = data.read_schedule(2027)
    assert table["backup"].tolist() == [False, False, True, False] and table["homePoints"].tolist() == [3, 3, 4, 0]
    done = data.load([2027])[0]
    assert done["margin"].tolist() == [1, 1, 1] and done["learn"].tolist() == pytest.approx([0.6, 0.6, 1])  # goals only
    assert schedule.missing_results(table, pd.Timestamp(NOW)) == 0
    assert oddsapi.disagreements(table, json.loads(data.BACKUP.read_text())) == (1, 1)  # 3-2 against 4-3


def test_says_so_when_the_backup_stands_in_for_long(season, backup):
    season([game(1, "2026-12-20"), game(3, "2026-12-26", (0, 0), (None, None), "scheduled")])
    backup(SCORE)
    assert data.old_inputs(2027, pd.Timestamp("2026-12-27T09:00Z")) == {}  # last night's result is only late
    assert data.old_inputs(2027, pd.Timestamp("2026-12-29T09:00Z")) == {"shots on goal": "2026-12-20"}


def test_reads_the_backup(monkeypatch):
    def side(name, score):
        return {"name": name, "score": score}

    teams = {"home_team": "Montréal Canadiens", "away_team": "St Louis Blues", "commence_time": "2026-12-27T00:10:00Z"}
    games = [{"id": "a", "completed": True, "scores": [side("St Louis Blues", "2"), side("Montréal Canadiens", "3")], **teams},
             {"id": "b", "completed": False, "scores": [side("St Louis Blues", "2"), side("Montréal Canadiens", "3")], **teams},
             {"id": "c", "completed": False, "scores": None, **teams}]

    class Response(io.BytesIO):
        headers = {}

    monkeypatch.setenv("ODDS_API_KEY", "key")
    monkeypatch.setattr(oddsapi.urllib.request, "urlopen", lambda *_, **__: Response(json.dumps(games).encode()))
    assert oddsapi.final_scores("nhl") == {"a": {"start": teams["commence_time"], "home": "montreal-canadiens", "away": "st-louis-blues",
                                                "home_points": 3, "away_points": 2}}


def test_a_dead_source_does_not_stop_the_backup(season, backup, monkeypatch):
    def dead(*_):
        raise OSError

    monkeypatch.setattr(data.balldontlie, "fetch_season", dead)
    monkeypatch.setattr(oddsapi, "final_scores", lambda league: {"new": SCORE})
    backup(SCORE)
    assert data.refresh(2027) is False and set(json.loads(data.BACKUP.read_text())) == {"0", "new"}  # older scores are kept
    monkeypatch.setattr(oddsapi, "final_scores", dead)
    monkeypatch.setattr(data.balldontlie, "fetch_season", lambda *_: [game(1, "2026-12-20")])
    assert data.refresh(2027) is True and len(json.loads(data.BACKUP.read_text())) == 2
