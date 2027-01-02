"""College football: reading the source's games, the turn of the year, and the live record."""

import contextlib
import io
import json
import sys
import urllib.error
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import archive  # noqa: E402
import league  # noqa: E402

from nocap.catalog import MODELS_DIR, NotCovered, current_season, load, season_name, slug  # noqa: E402
from nocap.cfb import data, models, predictor  # noqa: E402
from nocap.engine import record, schedule  # noqa: E402
from nocap.engine.predictor import matchup  # noqa: E402

MODEL = "cfb-team-ratings"
NOW = datetime(2027, 1, 2, 9, tzinfo=timezone.utc)
TEAMS = {1: ("Georgia", "SEC"), 2: ("Texas", "SEC"), 3: ("Iowa", "Big Ten"), 4: ("Notre Dame", "FBS Independents"), 5: ("UConn", "FBS Independents")}


def game(number, start, home, away, points=None, neutral=False, part="regular", **more):
    return {"id": number, "season": 2026, "seasonType": part, "startDate": start, "startTimeTBD": False, "completed": points is not None, "neutralSite": neutral,
            **{f"{side}{key}": value for side, team, i in (("home", home, 0), ("away", away, 1)) for key, value in {
                "Id": team, "Team": TEAMS[team][0], "Conference": TEAMS[team][1], "Classification": "fbs", "Points": points[i] if points else None}.items()}} | more


PLAYED = [game(1, "2026-09-05T16:00:00.000Z", 1, 3, (31, 10)), game(2, "2026-10-03T16:00:00.000Z", 2, 4, (20, 24)),
          game(3, "2026-11-07T16:00:00.000Z", 3, 2, (17, 21)), game(4, "2026-12-19T16:00:00.000Z", 1, 5, (40, 7), part="postseason")]
BOWL = game(5, "2027-01-02T21:00:00.000Z", 1, 4, neutral=True, part="postseason")


@pytest.fixture
def season(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "RAW", tmp_path / "raw" / "cfb")
    monkeypatch.setattr(data, "LAST", tmp_path / "raw" / "cfb-last.json")
    monkeypatch.setattr(data, "FIRST_SEASON", 2026)
    data.RAW.mkdir(parents=True)
    return lambda games, year=2026: (data.RAW / f"{year}.json").write_text(json.dumps(games))


@pytest.fixture
def publish(season, monkeypatch, tmp_path):
    def go(games, now=NOW):
        season(games)
        monkeypatch.setattr(league, "datetime", type("Clock", (), {"now": staticmethod(lambda zone: now)}))
        league.publish_ratings("cfb", tmp_path)
        return json.loads((tmp_path / f"{MODEL}.json").read_text())
    monkeypatch.setattr(schedule, "PROBLEMS", tmp_path / "problems.txt")
    return go


@pytest.mark.parametrize("day, year", [((2026, 8, 29), 2026), ((2026, 12, 31), 2026), ((2027, 1, 1), 2026), ((2027, 1, 25), 2026), ((2027, 8, 28), 2027)])
def test_january_belongs_to_the_season_that_started_in_august(day, year):
    assert current_season("cfb", date(*day)) == year
    assert season_name("cfb", 2026) == "2026-27"


def test_reads_only_games_between_two_top_teams_that_are_known(season):
    season([*PLAYED, BOWL, game(6, "2026-09-12T16:00:00.000Z", 1, 2, (50, 0), awayClassification="fcs"),
            game(7, "2027-01-15T00:30:00.000Z", 1, 2, homeId=None, homeTeam=None, homeClassification=None), game(8, None, 1, 2)])
    table = data.read_schedule(2026).set_index("id")
    assert table.index.tolist() == [1, 2, 3, 4, 5]
    assert table["neutralSite"].tolist() == [False, False, False, False, True]  # a playoff game on campus stays a home game
    assert table["status"].tolist() == ["final"] * 4 + ["scheduled"]


def test_each_season_has_its_own_members(season):
    season([game(1, "2026-09-05T16:00:00.000Z", 1, 3, (31, 10), awayClassification="fcs")])
    season([game(9, "2027-09-05T16:00:00.000Z", 1, 3, (31, 10))], 2027)
    assert len(data.read_schedule(2026)) == 0 and len(data.read_schedule(2027)) == 1


def test_independents_are_not_one_conference(season):
    season(PLAYED)
    games, conferences, _ = data.load([2026])
    assert len(games) == 4 and conferences[2026] == {1: "SEC", 2: "SEC", 3: "Big Ten", 4: 4, 5: 5}


def test_a_final_without_a_score_is_not_a_result(season):
    season([*PLAYED, BOWL | {"completed": True, "homePoints": 21}])
    assert len(data.load([2026])[0]) == 4


def test_predicts_a_january_bowl_and_the_record_agrees(publish, monkeypatch):
    ratings = publish([*PLAYED, BOWL])
    assert ratings["season"] == 2026 and ratings["results_through"] == "2026-12-19"
    answer = predictor.predict_game("Notre Dame", "Georgia", now=NOW, ratings=ratings)
    assert answer["inputs"]["neutral_site"] and answer["inputs"]["on_schedule"]
    assert answer["event"]["starts_at"] == "2027-01-02T16:00:00-05:00"
    saved = record.predict_upcoming(data.read_schedule(2026), {MODEL: ratings}, models.BASELINE, NOW).set_index("model")
    assert saved.loc[MODEL, "home_win_probability"] == pytest.approx(answer["outcomes"][0]["probability"], abs=0.0005)
    assert saved.loc[models.BASELINE, "home_win_probability"] == 0.5
    with pytest.raises(NotCovered):
        predictor.predict_game("Georgia", "Texas", "2027-09-04T19:30:00-04:00", now=NOW, ratings=ratings)


def test_a_bowl_gets_a_wider_range_and_the_same_chance(publish):
    ratings = publish([*PLAYED, BOWL])
    weights = load(MODELS_DIR / MODEL / "weights.json")
    assert weights["bowls"] == models.BOWL_DOUBT

    def error(day):  # without the days since the last result, which also add doubt
        p, _, details = matchup("georgia", "notre-dame", day, True, {**ratings, "uncertain_from": day.isoformat()})
        return p, details["typical_rating_error"] ** 2

    (regular, before), (bowl, after) = error(date(2026, 12, 13)), error(date(2026, 12, 14))
    assert bowl == regular and after - before == pytest.approx(models.BOWL_DOUBT, abs=2)
    assert error(date(2027, 1, 25)) == (bowl, after)


def row(**more):
    return {"saved_at": "2027-01-02T09:00:00+00:00", "game_id": 5, "home": "georgia", "away": "notre-dame", "home_id": 1, "away_id": 4,
            "model": MODEL, "version": "0.1.0", "home_win_probability": 0.7} | more


@pytest.mark.parametrize("final, scored, missed", [
    (BOWL | {"completed": True, "homePoints": 21, "awayPoints": 14}, 1, 0),
    (BOWL | {"completed": True, "homePoints": 21, "awayPoints": 14, "startDate": "2027-01-04T21:00:00.000Z"}, 1, 0),  # postponed
    (BOWL | {"completed": True, "homePoints": 21, "awayPoints": 14, "startDate": "2027-01-02T09:10:00.000Z"}, 0, 0),  # saved too late
    (BOWL, 0, 0),
    (game(5, BOWL["startDate"], 1, 2, (21, 14), neutral=True), 0, 1),  # another team took its place
])
def test_scores_only_the_game_we_predicted(season, final, scored, missed):
    season([*PLAYED, final])
    counts, left = record.settle(pd.DataFrame([row()]), data.read_schedule(2026))
    assert (len(counts), left) == (scored, missed)


def test_a_game_with_no_time_yet_counts_from_its_real_start(season):
    early = BOWL | {"startDate": "2027-01-03T05:00:00.000Z", "startTimeTBD": True}
    season([*PLAYED, early])
    table = data.read_schedule(2026)
    assert not schedule.upcoming(table, NOW)[0]["time_set"]
    season([*PLAYED, BOWL | {"startDate": "2027-01-02T09:05:00.000Z", "completed": True, "homePoints": 21, "awayPoints": 14}])
    assert len(record.settle(pd.DataFrame([row()]), data.read_schedule(2026))[0]) == 0


def test_a_final_waits_for_its_real_start(season):
    final = BOWL | {"startTimeTBD": True, "completed": True, "homePoints": 21, "awayPoints": 14}
    season([*PLAYED, final])
    counts, missed = record.settle(pd.DataFrame([row()]), data.read_schedule(2026))
    assert (len(counts), missed) == (0, 0)
    assert len(data.load([2026])[0]) == 5  # the ratings still learn from it
    season([*PLAYED, final | {"startTimeTBD": False}])
    assert len(record.settle(pd.DataFrame([row()]), data.read_schedule(2026))[0]) == 1


@pytest.mark.parametrize("name", [None, "", "  "])
def test_a_game_without_a_team_name_does_not_stop_the_rest(season, capsys, name):
    season([*PLAYED, BOWL, BOWL | {"id": 6, "awayTeam": name}])
    assert [g["away"] for g in schedule.upcoming(data.read_schedule(2026), NOW)] == ["notre-dame"]
    assert "::warning::1 games" in capsys.readouterr().out


@pytest.mark.parametrize("parts, last, today, whole", [
    ({"regular": 800, "postseason": 47}, {"regular": 800, "postseason": 44}, date(2027, 1, 2), True),
    ({"regular": 800}, {}, date(2027, 1, 2), False),
    ({"regular": 800}, {"regular": 800}, date(2026, 11, 20), True),  # no bowls announced yet
    ({"regular": 800}, {"regular": 800, "postseason": 44}, date(2026, 12, 20), False),
    ({"postseason": 47}, {}, date(2026, 12, 20), False),
    ({"regular": 300, "postseason": 47}, {"regular": 800, "postseason": 44}, date(2026, 12, 20), False),
    ({"regular": 798}, {"regular": 800}, date(2026, 10, 1), True),  # a few games were called off
    ({}, {}, date(2026, 8, 1), False),
])
def test_half_a_season_is_refused(parts, last, today, whole):
    listed = [[{"season": 2026, "seasonType": part} for part, n in counts.items() for _ in range(n)] for counts in (parts, last)]
    with contextlib.nullcontext() if whole else pytest.raises(ValueError, match="2026 are missing"):
        data.check_complete(2026, *listed, today)


def test_opening_day_uses_last_seasons_ratings(publish, season):
    season([game(9, "2027-08-28T16:00:00.000Z", 3, 1)], 2027)
    ratings = publish(PLAYED, datetime(2027, 8, 27, 12, tzinfo=timezone.utc))
    assert ratings["season"] == 2027 and ratings["results_through"] == "2026-12-19" and ratings["uncertain_from"] == "2027-08-28"
    assert {team["id"] for team in ratings["teams"]} == {"iowa", "georgia"}


def test_the_archive_never_brings_back_the_current_season(season, monkeypatch):
    now = datetime(2027, 1, 2, tzinfo=timezone.utc)
    monkeypatch.setattr(data, "FIRST_SEASON", 2024)
    monkeypatch.setattr(archive, "RAW", data.RAW.parent)
    monkeypatch.setattr(archive, "saved", lambda folder: {f"{s}.json": [(now, "hash", 1, f"{s}")] for s in (2024, 2025, 2026)})
    monkeypatch.setattr(archive, "unpack", lambda full, digest: b"[]")

    def brought(day):
        for path in data.RAW.glob("*"):
            path.unlink()
        archive.fill_cfb(day)
        return sorted(path.stem for path in data.RAW.glob("*"))

    assert brought(now) == ["2024", "2025"] and data.LAST.exists()  # this season's copy is kept apart
    assert brought(datetime(2027, 8, 20, tzinfo=timezone.utc)) == ["2024", "2025"]  # last season is downloaded once more
    assert brought(datetime(2027, 9, 1, tzinfo=timezone.utc)) == ["2024", "2025", "2026"]
    assert brought(datetime(2027, 3, 1, tzinfo=timezone.utc)) == []


def test_downloads_both_parts_of_a_season_and_waits_when_refused(season, monkeypatch):
    asked, waits = [], []

    def answer(request, timeout):
        asked.append(request.full_url)
        if len(asked) == 1:
            raise urllib.error.HTTPError(request.full_url, 429, "Too Many Requests", {}, None)
        return io.BytesIO(json.dumps([{"id": len(asked), "season": 2026, "seasonType": request.full_url.split("=")[-1]}]).encode())

    monkeypatch.setenv("CBBD_API_KEY", "key")
    monkeypatch.setattr(data.urllib.request, "urlopen", answer)
    monkeypatch.setattr(data.time, "sleep", waits.append)
    data.download([2026])
    assert waits == [20] and [url.split("?")[1] for url in asked[1:]] == ["year=2026&seasonType=regular", "year=2026&seasonType=postseason"]
    assert len(json.loads((data.RAW / "2026.json").read_text())) == 2


def test_nicknames_lead_to_schools():
    # Every school in the top division in 2026, by the source's names.
    names = {slug(name): name for name in ["App State", "BYU", "California", "UCF", "UConn", "Florida Atlantic", "Florida International", "Louisiana", "UL Monroe",
             "LSU", "Miami", "Miami (OH)", "Middle Tennessee", "Mississippi State", "Ole Miss", "North Dakota State", "Northern Illinois", "NC State", "Pittsburgh",
             "Sam Houston", "South Florida", "USC", "SMU", "Southern Miss", "TCU", "UTEP", "UTSA", "UAB", "UNLV", "Massachusetts", "North Carolina",
             "Western Kentucky", "Hawai'i", "San José State", "Texas A&M", "Texas", "Ohio", "Ohio State"]}
    assert set(predictor.NICKNAMES.values()) <= set(names)
    for asked, found in {"Hawaii": "hawaii", "San Jose St": "san-jose-state", "Texas A&M": "texas-am", "Texas": "texas", "Ohio": "ohio", "Miami (FL)": "miami", "UMass": "massachusetts"}.items():
        assert predictor.LEAGUE.find_team(asked, names) == found
