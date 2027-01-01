"""NHL: reading the source's games, moved teams, neutral sites, and learning from shots."""

import io
import json
from datetime import datetime, timezone

import pandas as pd
import pytest

from nocap import oddsapi, puckapi
from nocap.catalog import slug
from nocap.engine import backtest, backup as engine_backup, schedule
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
    assert engine_backup.disagreements(table, json.loads(data.BACKUP.read_text())) == (1, 1)  # 3-2 against 4-3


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


def puck(number, day, goals=(4, 3), state="OFF", home="Boston Bruins", away="Utah Mammoth", **more):
    return {"id": str(number), "gameDate": day, "startTime": f"{day}T23:30:00Z", "gameState": state, "gameType": "regular", "venue": "Home Arena",
            "homeTeamName": home, "awayTeamName": away, "homeScore": goals[0], "awayScore": goals[1], "endedIn": "OT" if state == "OFF" else None} | more


def box(home, away):
    return {"box_score": {"teams": {"home": {"shots": home}, "away": {"shots": away}}}}


@pytest.fixture
def sources(season, backup, monkeypatch):
    """Every source answers, unless a test changes that. `asked` lists what Puck API was asked."""
    asked = []
    monkeypatch.setattr(oddsapi, "final_scores", lambda league: {"new": SCORE})
    monkeypatch.setattr(data.balldontlie, "fetch_season", lambda *_: [game(1, "2026-12-20")])
    monkeypatch.setattr(puckapi, "games", lambda **query: asked.append(query) or [puck(21, "2026-12-26"), puck(22, "2027-01-02", (None, None), "FUT")])
    monkeypatch.setattr(puckapi, "box_scores", lambda ids: asked.append(list(ids)) or {i: box(31, 20) for i in ids})
    monkeypatch.setattr(puckapi, "injuries", lambda: {"injuries": []})
    return asked


def dead(*_, **__):
    raise OSError


def test_one_dead_source_does_not_stop_the_others(sources, monkeypatch):
    data.BACKUP.write_text(json.dumps({"old": SCORE}))
    assert data.refresh(2027, NOW) == {"The Odds API", "Puck API", "BALLDONTLIE"}
    assert set(json.loads(data.BACKUP.read_text())) == {"old", "new"}  # older scores are kept
    for source, call, name in ((oddsapi, "final_scores", "The Odds API"), (puckapi, "games", "Puck API"), (data.balldontlie, "fetch_season", "BALLDONTLIE")):
        with monkeypatch.context() as patch:
            patch.setattr(source, call, dead)
            assert data.refresh(2027, NOW) == {"The Odds API", "Puck API", "BALLDONTLIE"} - {name}


def test_puck_keeps_one_season_up_to_date(sources, monkeypatch):
    data.refresh(2027, NOW)
    assert sources == [{"season": "20262027"}, ["21"]]  # everything the first time
    later = [puck(21, "2026-12-26"), puck(23, "2027-01-05", (None, None), "FUT")]
    monkeypatch.setattr(puckapi, "games", lambda **query: sources.append(query) or later)
    data.refresh(2027, NOW)
    assert sources[2:] == [{"date_from": "2026-12-18", "date_to": "2027-01-18"}, ["21"]]
    kept = json.loads((data.RAW / "2027-puck.json").read_text())
    assert set(kept["games"]) == {"21", "23"}  # game 22 left these days, so it has moved
    assert kept["shots"] == {"21": [31, 20]}


def test_puck_fills_scores_and_shots(season, sources):
    data.refresh(2027, NOW)
    season([game(1, "2026-12-20"), game(3, "2026-12-26", (0, 0), (None, None), "scheduled")])
    table = data.read_schedule(2027)
    assert table[["homePoints", "awayPoints", "homeShots", "awayShots"]].iloc[1].tolist() == [4, 3, 31, 20]
    assert not table["backup"].any() and data.old_inputs(2027, pd.Timestamp("2026-12-29T09:00Z")) == {}  # nothing is lost
    season([game(3, "2026-12-26", (5, 2), (None, None))])  # the main source has the score, and it wins
    assert data.read_schedule(2027)[["homePoints", "homeShots"]].iloc[0].tolist() == [5, 31]


def test_puck_can_replace_the_main_source(season, sources):
    data.refresh(2027, NOW)
    season([game(3, "2026-12-26", (0, 0), (None, None), "scheduled"), game(4, "2026-12-30", (0, 0), (None, None), "scheduled")])
    data.use_puck(2027)
    table = data.read_schedule(2027)
    assert table["id"].tolist() == [3, 22]  # a known game keeps its id, for the live record. Game 4 was moved
    assert table["status"].tolist() == ["final", "scheduled"] and table["homeShots"].iloc[0] == 31 and table["periods"].iloc[0] == 4
    assert len(data.load([2027])[0]) == 1


def test_a_team_is_one_team_in_every_source(season):
    season([game(1, "2026-04-10", home="Montréal Canadiens")], 2026)
    season([puckapi.same_shape(puck(21, "2026-12-26", home="Montreal Canadiens"), [31, 20])])
    games = data.load([2026, 2027])[0]
    assert games["home"].nunique() == 1  # or its history would be lost


def test_asks_again_for_box_scores_left_out(monkeypatch):
    def ask(tool, body):
        first, *rest = body["game_ids"]
        return {"games": [{"game_id": first, **(box(1, 2) if first != "3" else {"box_score": None})}], "not_returned": rest}, "500"

    monkeypatch.setattr(puckapi, "_ask", ask)
    monkeypatch.setattr(puckapi, "PAUSE", 0)
    assert list(puckapi.box_scores([str(i) for i in range(1, 10)])) == ["1", "2", "4", "5", "6", "7", "8", "9"]


def test_a_tied_final_is_not_a_result(season, backup, sources):
    tied = game(3, "2026-12-26", (0, 0), (None, None))
    season([game(1, "2026-12-20"), tied])
    table = data.read_schedule(2027)
    assert table["status"].tolist() == ["final", data.NO_SCORE] and schedule.missing_results(table, pd.Timestamp(NOW)) == 1
    backup(SCORE | {"away_points": 4})  # a tie is no better from the backup
    assert data.read_schedule(2027)["status"].iloc[1] == data.NO_SCORE
    backup(SCORE)
    table = data.read_schedule(2027)
    assert table[["status", "homePoints", "awayPoints"]].iloc[1].tolist() == ["final", 4, 3] and len(data.load([2027])[0]) == 2
    assert schedule.missing_results(table, pd.Timestamp(NOW)) == 0


def test_the_alarm_stops_when_the_source_recovers(season, backup):
    backup(SCORE)
    gap = game(3, "2026-12-26", (0, 0), (None, None), "scheduled")
    season([game(1, "2026-12-20"), gap])
    later = pd.Timestamp("2027-01-01T09:00Z")
    assert data.old_inputs(2027, later) == {"shots on goal": "2026-12-20"}
    season([game(1, "2026-12-20"), gap, game(5, "2026-12-30")])  # new results come with shots again, and game 3 never gets its own
    assert data.old_inputs(2027, later) == {} and data.read_schedule(2027)["backup"].tolist() == [False, True, False]
