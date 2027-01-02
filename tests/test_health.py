"""The checks that notice a broken server, and jobs that never ran."""

import contextlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import check_server  # noqa: E402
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
    ([(5, 20), (5, 540)], False),  # hours since the start, and minutes from saving to the start
    ([(5, 15)], False),
    ([(5, 14)], True),  # too late to count
    ([(5, -10)], True),
    ([(5, 50)], True),  # the morning job, before an early game
    ([(5, 540), (3, 660)], True),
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
