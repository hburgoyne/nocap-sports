"""NBA: reading the source's games, team names, and tired legs."""

import json
from datetime import datetime, timezone

import pytest

from nocap.engine import schedule
from nocap.engine.predictor import matchup
from nocap.nba import data
from nocap.nba.predictor import predict_game

NOW = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)
TEAMS = ["Los Angeles Lakers", "LA Clippers", "Boston Celtics", "New York Knicks", "Brooklyn Nets",
         "Philadelphia 76ers", "Portland Trail Blazers", "Oklahoma City Thunder"]


def published(upcoming=(), last_played="2026-12-26"):
    return {
        "model": "nba-team-ratings", "season": 2027, "results_through": "2026-12-27", "upcoming": list(upcoming),
        "teams": [{"id": schedule.slug(t), "name": t, "rating": 0, "last_played": last_played} for t in TEAMS],
        "covariance": [[4.0 if i == j else 0.0 for j in range(i + 1)] for i in range(len(TEAMS))],
    }


@pytest.mark.parametrize("asked", ["LA", "Los Angeles", "City"])
def test_vague_names_are_not_guessed(asked):
    with pytest.raises(ValueError, match="could be|No single"):
        predict_game(asked, "Celtics", "2027-01-16T19:30:00-05:00", now=NOW, ratings=published())


@pytest.mark.parametrize("asked, team", [
    ("NY Knicks", "new-york-knicks"), ("OKC Thunder", "oklahoma-city-thunder"), ("Philly", "philadelphia-76ers"),
    ("Lakers", "los-angeles-lakers"), ("LA Lakers", "los-angeles-lakers"), ("LAL", "los-angeles-lakers"),
    ("Los Angeles Clippers", "la-clippers"), ("Sixers", "philadelphia-76ers"), ("Blazers", "portland-trail-blazers"),
    ("OKC", "oklahoma-city-thunder"), ("New York", "new-york-knicks"),
])
def test_team_names(asked, team):
    result = predict_game(asked, "Celtics", "2027-01-10T19:00:00-05:00", now=NOW, ratings=published())
    assert result["event"]["participants"][0]["id"] == team
    assert result["event"]["league"] == "NBA"


def test_unclear_team_is_refused():
    with pytest.raises(ValueError, match="No single NBA team"):
        predict_game("Seattle", "Celtics", "2027-01-10T19:00:00-05:00", now=NOW, ratings=published())


def test_a_team_that_plays_the_night_before_is_marked_down():
    game = {"home": "boston-celtics", "away": "brooklyn-nets", "starts_at": "2027-01-02T19:00:00-05:00"}
    day = datetime(2027, 1, 3).date()
    fresh = matchup("boston-celtics", "new-york-knicks", day, False, published())
    tired = matchup("boston-celtics", "new-york-knicks", day, False, published([game]))
    assert tired[0] < fresh[0] and tired[2]["tired_legs_points"] < 0 == fresh[2]["tired_legs_points"]
    already = matchup("boston-celtics", "new-york-knicks", datetime(2026, 12, 27).date(), False, published())
    assert already[2]["tired_legs_points"] == 0  # both played the night before


def test_reads_the_source(monkeypatch, tmp_path):
    def game(number, day, points=(110, 100), state="final", **more):
        return {
            "id": number, "date": day, "datetime": f"{day}T23:30:00.000Z", "status": "Final", "status_state": state,
            "postseason": False, "ist_stage": None, "home_team": {"id": 1, "full_name": "Boston Celtics"},
            "visitor_team": {"id": 2, "full_name": "Brooklyn Nets"},
            "home_team_score": points[0], "visitor_team_score": points[1],
        } | more

    games = [
        game(1, "2026-11-01"), game(2, "2026-11-03", (99, 99)),  # a tie is an error in the data
        game(3, "2026-12-15", ist_stage="Championship"), game(4, "2026-12-16", datetime=None),
        game(5, "2026-12-30", (0, 0), "scheduled", status="2026-12-31T00:30:00Z"),
    ]
    (tmp_path / "2027.json").write_text(json.dumps(games))
    monkeypatch.setattr(data, "RAW", tmp_path)
    table = data.read_schedule(2027)
    done = schedule.finished(table, 2027)
    assert done["date"].tolist() == [20261101, 20261215, 20261216]
    assert done["at_home"].tolist() == [1, 0, 1] and done["margin"].tolist() == [10, 10, 10]
    assert [g["starts_at"] for g in schedule.upcoming(table, NOW)] == ["2026-12-30T18:30:00-05:00"]
