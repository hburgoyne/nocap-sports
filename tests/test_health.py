"""The checks that notice a broken server, jobs that never ran, and gaps in the live record and the archive."""

import contextlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import check_server  # noqa: E402
import check_timer  # noqa: E402
import health  # noqa: E402

NOW = datetime(2027, 1, 10, 21, tzinfo=timezone.utc)


def test_no_server():
    assert check_server.problem("http://127.0.0.1:1/mcp") == "URLError"


@pytest.mark.parametrize("answers, fails", [([None], False), (["HTTPError 500", None], False), (["HTTPError 500"] * 2, True)])
def test_one_bad_moment_is_not_an_outage(monkeypatch, answers, fails):
    left = iter(answers)
    monkeypatch.setattr(check_server, "problem", lambda: next(left))
    with pytest.raises(SystemExit, match="HTTPError 500") if fails else contextlib.nullcontext():
        check_server.main(wait=0)


@pytest.mark.parametrize("hours, season, now, bad", [
    (20, 2027, NOW, False),
    (50, 2027, NOW, True),
    (50, 2026, NOW, True),  # still last season's
    (50, 2026, datetime(2026, 10, 2, tzinfo=timezone.utc), False),  # no dates yet, so last season's file stays
    (50, 2027, datetime(2026, 10, 30, tzinfo=timezone.utc), True),
    (50, 2027, datetime(2027, 8, 1, tzinfo=timezone.utc), False),  # summer
])
def test_old_ratings(tmp_path, hours, season, now, bad):
    (tmp_path / "nba-ratings.json").write_text(json.dumps({"season": season, "updated_at": (now - timedelta(hours=hours)).isoformat()}))
    assert any(problem.startswith("nba") for problem in health.old_ratings(tmp_path, now)) == bad


@pytest.mark.parametrize("month, missing", [
    (1, {"cbb", "nba", "nfl", "nhl"}),
    (2, {"cbb", "nba", "nhl"}),  # the NFL ends early in the month
    (3, {"cbb", "nba", "nhl"}),  # baseball may have no schedule yet
    (6, {"mlb"}),
    (8, {"mlb"}),  # college football opens at the end of the month
    (9, {"cfb", "mlb"}),
    (10, {"cfb", "nfl"}),  # the others open during the month
    (11, {"cbb", "cfb", "nba", "nfl", "nhl"}),
])
def test_missing_ratings(tmp_path, month, missing):
    found = health.old_ratings(tmp_path, datetime(2027, month, 15, tzinfo=timezone.utc))
    tennis = {"atp", "wta"} if month < 11 else set()  # all year but for the end
    assert {problem.split(":")[0] for problem in found} == missing | tennis


@pytest.mark.parametrize("games, bad", [
    ([(5, 20)], False),  # hours since the start, and minutes from saving to the start
    ([(5, 15)], False),
    ([(5, 14)], True),  # too late to count
    ([(5, -10)], True),
    ([(5, 50)], True),  # the morning job, before an early game
    ([(5, 540), (3, 660)], True),
    ([(5, 20), (4, 20), (3, 660)], False),  # one late run is not an outage
    ([(5, 20), (4, 540), (3, 660)], True),
    ([(30, 540), (-4, 540)], False),  # no games in the past day
    ([], False),
])
def test_no_pregame(tmp_path, games, bad):
    folder = tmp_path / "nba" / "2027"
    folder.mkdir(parents=True)
    for i, (ago, lead) in enumerate(games):
        start = NOW - timedelta(hours=ago)
        (folder / f"{i}.csv").write_text(f"saved_at,game_id,starts_at\n{(start - timedelta(minutes=lead)).isoformat()},{i},{start.isoformat()}\n")
    assert bool(health.no_pregame(tmp_path, NOW)) == bad


MADE = NOW - timedelta(hours=5)


def game(i, hours, status="final"):
    """A game that starts this many hours after the ratings were made."""
    return {"id": i, "startDate": (MADE + timedelta(hours=hours)).isoformat(), "startTimeTbd": False, "status": status, "neutralSite": False,
            "homeTeam": "Utah Jazz", "homeTeamId": 1, "awayTeam": "Miami Heat", "awayTeamId": 2, "homePoints": 100, "awayPoints": 90}


GAMES = [game(1, -60), game(2, -20), game(3, -12), game(4, 10, "scheduled"), game(5, 30, "scheduled")]


@pytest.fixture
def day(tmp_path):
    """A healthy day: two runs of predictions, a schedule, and the summary that the daily job wrote."""
    folder = tmp_path / "nba" / "2027"
    folder.mkdir(parents=True)
    ratings = {"season": 2027, "updated_at": MADE.isoformat()}

    def run(name, at, ids, **changes):
        rows = [{"saved_at": at.isoformat(), "game_id": i, "starts_at": next(g["startDate"] for g in GAMES if g["id"] == i), "home": "utah-jazz", "away": "miami-heat",
                 "home_id": 1, "away_id": 2, "model": model, "version": "1", "home_win_probability": 0.6, "low_80": low, "high_80": high} | changes
                for i in ids for model, low, high in (("nba-team-ratings", 0.5, 0.7), ("nba-home-rate", None, None))]
        pd.DataFrame(rows).to_csv(folder / f"{name}.csv", index=False)

    run("1", MADE - timedelta(hours=70), [1, 2, 3])
    run("2", MADE + timedelta(minutes=2), [4, 5])
    (tmp_path / "nba" / "summary.json").write_text(json.dumps({"updated_at": (MADE + timedelta(minutes=2)).isoformat(), "games_scored": 3, "games_missed": 0}))

    def problems(games=GAMES, league="nba"):
        schedule = pd.DataFrame(games)
        return health.record_problems(league, ratings, tmp_path, schedule) + health.archive_problems(league, ratings, tmp_path, schedule)

    return SimpleNamespace(folder=folder, run=run, problems=problems, ratings=ratings)


def test_a_healthy_day(day):
    assert day.problems() == []


def test_a_game_left_out_of_todays_predictions(day):
    day.run("2", MADE + timedelta(minutes=2), [4])
    assert [p for p in day.problems() if "nba-team-ratings has no new prediction for 1 of the 2 games" in p]
    (day.folder / "2.csv").unlink()  # the job finished, but saved nothing
    assert [p for p in day.problems() if "nba-home-rate has no new prediction for 2 of the 2 games" in p]


@pytest.mark.parametrize("changes", [{"home_win_probability": None}, {"home_win_probability": 1.0}, {"low_80": 0.65, "high_80": 0.7}, {"low_80": None, "high_80": None}])
def test_an_impossible_number(day, changes):
    day.run("2", MADE + timedelta(minutes=2), [4, 5], **changes)
    assert [p for p in day.problems() if "impossible or missing number" in p]


def test_a_game_with_no_prediction_in_time(day):
    day.run("1", MADE - timedelta(hours=70), [1, 2])
    assert [p for p in day.problems() if "1 games of the last two days finished with no prediction that counts (1 not_predicted)" in p]


@pytest.mark.parametrize("first, bad", [
    (game(1, -60, "scheduled"), True),
    (game(1, -60, "postponed"), False),
    (game(1, 200, "scheduled"), False),  # moved to another day
    (None, True),  # gone from the schedule
])
def test_a_game_that_never_got_a_result(day, first, bad):
    assert any("have no result" in p for p in day.problems([g for g in (first, *GAMES[1:]) if g])) == bad


def test_an_archive_without_todays_files(day):
    old = [game(1, -60), game(2, -20), game(3, -12, "scheduled"), *GAMES[3:]]
    assert day.problems(old) == ["the archive's files give 2 games scored and 0 missed, but the record says 3 and 0, so the archive may lack today's files"]


def test_trouble_with_one_league_is_reported_and_does_not_stop_the_rest(day, monkeypatch, tmp_path):
    (tmp_path / "nba-ratings.json").write_text(json.dumps(day.ratings))
    monkeypatch.setattr(health.archive, "restore", lambda *_: 1 / 0)
    assert health.record_and_archive(tmp_path, tmp_path, NOW) == [
        "nba: its record and archive could not be checked: ZeroDivisionError. Look at the Daily ratings workflow."]


@pytest.mark.parametrize("kept, bad", [(0, False), (5, False), (-60, True), (None, True)])
def test_an_injury_list_that_was_not_kept(monkeypatch, tmp_path, kept, bad):
    checked = NOW - timedelta(hours=2)
    monkeypatch.setattr(health.archive, "RAW", tmp_path)

    def restore(folder, to, as_of, wanted):
        if kept is not None:
            (to / folder).mkdir()
            (to / folder / "injuries-used.json").write_text(json.dumps({"checked": (checked + timedelta(minutes=kept)).isoformat()}))

    monkeypatch.setattr(health.archive, "restore", restore)
    ratings = {"updated_at": checked.isoformat()}
    assert bool(health.injuries_not_kept(ratings, {"checked_at": checked.isoformat(), "out": {}}, NOW)) == bad
    assert health.injuries_not_kept(ratings, {"checked_at": (NOW - timedelta(minutes=5)).isoformat(), "out": {}}, NOW) == []  # still being saved
    assert health.injuries_not_kept(ratings, {"checked_at": checked.isoformat()}, NOW) == []  # no source answered, and the daily job said so
    for old in ({}, {"checked_at": (checked - timedelta(days=1)).isoformat(), "out": {}}):
        assert "older than the ratings" in health.injuries_not_kept(ratings, old, NOW)[0]


def test_a_nearly_full_archive(monkeypatch):
    monkeypatch.setattr(health.archive, "saved", lambda folder: {"a": [(NOW, "", health.FULL if folder == "nba" else 1, "")]})
    assert health.archive_size()
    monkeypatch.setattr(health.archive, "saved", lambda folder: {})
    assert not health.archive_size()


@pytest.mark.parametrize("found, bad", [
    ([(70, "Server check", "success")], False),
    ([(140, "Server check", "success")], True),
    ([(5, "NBA pregame", "success"), (140, "Server check", "success")], True),  # the other timer does not count
    ([(5, "Server check", "failure"), (65, "Server check", None), (140, "Server check", "success")], True),
    ([], True),
])
def test_a_timer_that_stopped(found, bad):
    runs = [{"created_at": f"{NOW - timedelta(minutes=ago):%Y-%m-%dT%H:%M:%SZ}", "display_title": title, "conclusion": end} for ago, title, end in found]
    assert bool(check_timer.problem(runs, NOW)) == bad
