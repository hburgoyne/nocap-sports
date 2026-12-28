"""The live record: only predictions saved before a game may count."""

import copy
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from nocap.basketball import record

NOW = datetime(2026, 12, 26, 15, tzinfo=timezone.utc)
BASELINE = "cbb-home-rate"
RATINGS = {
    "model": "cbb-team-ratings", "season": 2027, "results_through": "2026-12-25",
    "teams": [{"id": "duke", "name": "Duke", "rating": 60}, {"id": "miami-oh", "name": "Miami (OH)", "rating": 0}],
    "covariance": [[8.0], [0.0, 8.0]],
}


def game(number, hours, status="scheduled", points=(None, None), teams=("Duke", "Miami (OH)")):
    return {
        "id": number, "startDate": (NOW + timedelta(hours=hours)).isoformat(), "status": status,
        "homeTeam": teams[0], "awayTeam": teams[1], "neutralSite": False,
        "homePoints": points[0], "awayPoints": points[1],
    }


def save(games, now=NOW):
    return record.predict_upcoming(pd.DataFrame(games), {"cbb-team-ratings": RATINGS}, BASELINE, now)


def test_predicts_only_games_that_start_soon():
    games = [game(1, 0.1), game(2, 5), game(3, 47), game(4, 49), game(5, -2), game(6, 5, "postponed")]
    saved = record.predict_upcoming(
        pd.DataFrame(games), {"cbb-team-ratings": RATINGS, "cbb-roster-ratings": RATINGS}, BASELINE, NOW
    )
    assert set(saved["game_id"]) == {2, 3}
    assert set(saved["model"]) == {"cbb-team-ratings", "cbb-roster-ratings", "cbb-home-rate"}
    assert saved["home_win_probability"].between(0, 1, inclusive="neither").all()


def test_last_prediction_before_the_start_counts():
    first, second = save([game(1, 30)]), save([game(1, 30)], NOW + timedelta(hours=24))
    saved = pd.concat([first, second])
    # The game was moved up, so the second prediction came too late.
    counts, missed = record.settle(saved, pd.DataFrame([game(1, 23, "final", (80, 70))]))
    assert set(counts["saved_at"]) == {pd.Timestamp(NOW)} and missed == 0
    counts, _ = record.settle(saved, pd.DataFrame([game(1, 30, "final", (80, 70))]))
    assert set(counts["saved_at"]) == {pd.Timestamp(NOW + timedelta(hours=24))}
    assert len(counts) == 2  # one for each model


def test_missed_games_are_counted_and_earlier_games_are_not():
    saved = save([game(1, 5)])
    results = [game(1, 5, "final", (80, 70)), game(2, 6, "final", (70, 80)), game(3, -20, "final", (70, 80))]
    summary = record.summarize(saved, pd.DataFrame(results), BASELINE, NOW)
    assert (summary["games_scored"], summary["games_missed"]) == (1, 1)


def test_result_follows_the_team_if_home_and_away_are_swapped():
    counts, _ = record.settle(
        save([game(1, 5)]), pd.DataFrame([game(1, 5, "final", (60, 90), ("Miami (OH)", "Duke"))])
    )
    assert counts["home_win"].tolist() == [1, 1]


def test_new_version_is_scored_beside_the_baseline_on_the_same_games():
    old, new = save([game(1, 5)]), save([game(2, 30)], NOW + timedelta(hours=10))
    new.loc[new["model"] == "cbb-team-ratings", "version"] = "9.9.9"
    results = pd.DataFrame([game(1, 5, "final", (80, 70)), game(2, 30, "final", (60, 70))])
    summary = record.summarize(pd.concat([old, new]), results, BASELINE, NOW)
    rows = {(m["model"], m["version"]): m for m in summary["models"]}
    assert rows["cbb-team-ratings", "9.9.9"]["games"] == 1
    assert rows["cbb-team-ratings", "9.9.9"]["baseline_log_loss"] > 1  # the home team lost
    assert "9.9.9" in record.page({("cbb", "College", 2027, "Credit."): summary})


def test_page_before_any_game_is_scored():
    summary = record.summarize(save([game(1, 5)]), pd.DataFrame([game(1, 5)]), BASELINE, NOW)
    assert summary["games_scored"] == 0 and summary["models"] == []
    assert "0 games scored" in record.page({("cbb", "College", 2027, "Credit."): summary})


def test_tool_never_claims_certainty():
    from nocap.cbb.predictor import predict_game

    ratings = copy.deepcopy(RATINGS)
    ratings["teams"][0]["rating"] = 200
    result = predict_game("Duke", "Miami (OH)", "2026-12-27T18:00:00-05:00", now=NOW, ratings=ratings)
    assert [o["probability"] for o in result["outcomes"]] == pytest.approx([0.999, 0.001])


def test_contributed_models_get_rows_and_a_broken_one_is_skipped(capsys):
    def good(games):
        return [(0.7, 0.6, 0.8)] * len(games)

    def broken(games):
        raise RuntimeError("secret raw data")

    contributed = [("cbb-good", "0.1.0", good), ("cbb-broken", "0.1.0", broken)]
    saved = record.predict_upcoming(pd.DataFrame([game(1, 5), game(2, 6)]), {"cbb-team-ratings": RATINGS}, BASELINE, NOW, contributed)
    assert set(saved["model"]) == {"cbb-team-ratings", "cbb-home-rate", "cbb-good"}
    assert (saved[saved["model"] == "cbb-good"]["home_win_probability"] == 0.7).all()
    printed = capsys.readouterr().out
    assert "cbb-broken" in printed and "secret" not in printed
