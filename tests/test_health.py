"""The check that notices jobs that never ran."""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import health  # noqa: E402

NOW = datetime(2027, 1, 10, 21, tzinfo=timezone.utc)


def test_no_server():
    assert health.no_server("http://127.0.0.1:1/mcp") == ["The live server does not work: URLError. Look at its logs on Vercel."]


@pytest.mark.parametrize("hours, season, now, bad", [
    (20, 2027, NOW, False),
    (50, 2027, NOW, True),
    (50, 2026, NOW, False),  # a new season has no dates yet, so last season's file stays
    (50, 2027, datetime(2027, 8, 1, tzinfo=timezone.utc), False),  # summer
])
def test_old_ratings(tmp_path, hours, season, now, bad):
    (tmp_path / "nba-ratings.json").write_text(json.dumps({"season": season, "updated_at": (now - timedelta(hours=hours)).isoformat()}))
    assert bool(health.old_ratings(tmp_path, now)) == bad


@pytest.mark.parametrize("games, bad", [
    ([(5, 0.4), (5, 9)], False),  # hours since the start, and hours from saving to the start
    ([(5, 9), (3, 11)], True),
    ([(30, 9), (-4, 9)], False),  # no games in the past day
    ([], False),
])
def test_no_pregame(tmp_path, games, bad):
    folder = tmp_path / "nba" / "2027"
    folder.mkdir(parents=True)
    for i, (ago, lead) in enumerate(games):
        start = NOW - timedelta(hours=ago)
        (folder / f"{i}.csv").write_text(f"saved_at,game_id,starts_at\n{(start - timedelta(hours=lead)).isoformat()},{i},{start.isoformat()}\n")
    assert bool(health.no_pregame(tmp_path, NOW)) == bad
