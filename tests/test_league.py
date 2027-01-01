"""The daily ratings file, before and after a season's first result."""

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import league  # noqa: E402

from nocap.cbb import data, models  # noqa: E402
from nocap.engine import backtest, predictor, schedule  # noqa: E402

MODEL = "cbb-roster-ratings"
LEAGUES = {1: "ACC", 2: "ACC", 3: "SEC"}
NAMES = {1: "Duke", 2: "Virginia", 3: "Auburn"}


def game(number, start, home, away, points=None):
    return {"id": number, "startDate": start, "startTimeTbd": False, "neutralSite": False, "seasonType": "regular",
            "status": "final" if points else "scheduled",
            **{f"{side}{key}": value for side, team, scored in (("home", home, 0), ("away", away, 1)) for key, value in {
                "Team": NAMES[team], "TeamId": team, "Conference": LEAGUES[team], "Points": points[scored] if points else None}.items()}}


LAST = [game(1, "2026-04-01T23:00Z", 1, 2, (80, 70)), game(2, "2026-04-02T23:00Z", 3, 1, (60, 75))]
OPENERS = [game(3, "2026-11-02T23:00Z", 1, 2), game(4, "2026-11-05T23:00Z", 2, 3)]


@pytest.fixture
def publish(monkeypatch, tmp_path):
    def go(now, listed):
        seasons = {2026: pd.DataFrame(LAST), 2027: pd.DataFrame(listed)}
        games = pd.concat([schedule.finished(g, s) for s, g in seasons.items()]).reset_index(drop=True)
        rosters = {2027: {1: {"back": 0.9, "from": {}, "skill_back": 1.0, "skill_new": 0.0},
                          2: {"back": 0.1, "from": {}, "skill_back": 0.0, "skill_new": 0.0}}}
        history = games, dict.fromkeys(seasons, LEAGUES), rosters
        monkeypatch.setattr(data, "load", lambda *_: history)
        monkeypatch.setattr(data, "read_schedule", lambda season: seasons[season])
        monkeypatch.setattr(league, "datetime", type("Clock", (), {"now": staticmethod(lambda zone: now)}))
        league.publish_ratings("cbb", tmp_path)
        return json.loads((tmp_path / f"{MODEL}.json").read_text()), history
    return go


def test_opening_games_get_the_ratings_our_tests_used(publish):
    early, _ = publish(datetime(2026, 11, 1, 12, tzinfo=timezone.utc), OPENERS)
    assert early["results_through"] == "2026-04-02" and early["season"] == 2027 and len(early["upcoming"]) == 2
    after, history = publish(datetime(2026, 11, 3, 12, tzinfo=timezone.utc), [OPENERS[0] | {"status": "final", "homePoints": 90, "awayPoints": 60}, OPENERS[1]])
    assert after["results_through"] == "2026-11-02" and "uncertain_from" not in after
    assert after["teams"][0]["rating"] > early["teams"][0]["rating"]

    # The test rated the first game after one summer, and no more than that.
    rated, _ = backtest.rate(*history, models.SETTINGS[MODEL])
    opener = rated.iloc[-1]
    found = predictor.matchup("duke", "virginia", date(2026, 11, 2), False, early)[2]
    assert found["team_ratings"]["duke"] - found["team_ratings"]["virginia"] + early["teams"][0]["home_edge"] == pytest.approx(opener["gap"], abs=0.03)
    assert found["typical_rating_error"] == pytest.approx(opener["variance"] ** 0.5, abs=0.06)
    later = predictor.matchup("duke", "virginia", date(2027, 1, 12), False, early)[2]
    assert later["typical_rating_error"] > found["typical_rating_error"]


BEFORE = datetime(2026, 11, 1, 12, tzinfo=timezone.utc)


@pytest.mark.parametrize("listed", [
    pd.DataFrame(OPENERS).assign(status="postponed"), pd.DataFrame(OPENERS).assign(status="canceled"), pd.DataFrame(OPENERS).iloc[:0]])
def test_nothing_is_published_without_an_opening_day(publish, tmp_path, capsys, listed):
    before = tmp_path / f"{MODEL}.json"
    before.write_text('"last ratings"')
    assert publish(BEFORE, listed)[0] == "last ratings" and list(tmp_path.iterdir()) == [before]
    assert "::warning::" in capsys.readouterr().out


def test_the_opening_day_is_the_first_one_played(publish):
    first = game(5, "2026-11-01T23:00Z", 1, 3) | {"status": "postponed"}
    late = OPENERS[0] | {"startDate": "2026-11-03T02:00Z"}  # still the evening of the 2nd, Eastern
    assert publish(BEFORE, [first, late, OPENERS[1]])[0]["uncertain_from"] == "2026-11-02"
