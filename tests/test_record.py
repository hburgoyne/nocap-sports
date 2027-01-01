"""The live record: only predictions saved before a game may count."""

import copy
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

from nocap.engine import record, schedule
from nocap.scoring import compare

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


def test_a_prediction_counts_only_for_the_teams_it_names():
    first = save([game(1, 5)])
    changed = pd.DataFrame([game(1, 5, "final", (80, 70), ("Duke", "Syracuse"))])
    counts, missed = record.settle(first, changed)
    assert counts.empty and missed == 1
    # The matchup changed back after a later forecast for other teams, so the earlier one is the last that fits.
    other = first.assign(away="syracuse", saved_at=(NOW + timedelta(hours=1)).isoformat())
    counts, missed = record.settle(pd.concat([first, other]), pd.DataFrame([game(1, 5, "final", (80, 70))]))
    assert set(counts["saved_at"]) == {pd.Timestamp(NOW)} and missed == 0


def test_a_renamed_team_is_still_known_by_its_id():
    ids = {"homeTeamId": 7, "awayTeamId": 9}
    new = save([game(1, 5) | ids])
    old = save([game(2, 6)]).drop(columns=["home_id", "away_id"])  # saved before we kept ids, which turns the rest into decimals
    results = [game(1, 5, "final", (60, 90), ("Duke", "Miami University")) | ids, game(2, 6, "final", (80, 70)) | ids]
    counts, missed = record.settle(pd.concat([new, old]), pd.DataFrame(results))
    assert counts.groupby("game_id")["home_win"].first().to_dict() == {1: 0, 2: 1} and missed == 0
    swapped = pd.DataFrame([game(1, 5, "final", (60, 90), ("Miami University", "Duke")) | {"homeTeamId": 9, "awayTeamId": 7}])
    assert record.settle(new, swapped)[0]["home_win"].tolist() == [1, 1]


@pytest.mark.parametrize("points", [(float("nan"), 2), (70, None), (-1, 2), (70.5, 2)])
def test_a_final_without_a_real_score_waits(points):
    results = pd.DataFrame([game(1, 5, "final", points), game(2, 6, "final", (70, 0))])
    counts, missed = record.settle(save([game(1, 5), game(2, 6)]), results)
    assert set(counts["game_id"]) == {2} and missed == 0


def test_scores_sent_as_text_are_read_as_numbers():
    results = pd.DataFrame([game(1, 5, "final", ("100", "98")), game(2, 6, "final", ("2", 2)), game(3, 30, "final", ("70", "0"))])
    counts, missed = record.settle(save([game(1, 5), game(2, 6), game(3, 30)]), results)
    assert counts.groupby("game_id")["home_win"].first().to_dict() == {1: 1, 3: 1} and missed == 0  # the second is a tie
    table = schedule.finished(results.assign(homeTeamId=1, awayTeamId=2, homeConference="A", awayConference="A", seasonType="regular"), 2027)
    assert table["margin"].tolist() == [2, 70]


@pytest.mark.parametrize("bad", [pd.Series([pd.NA], dtype="Int64"), pd.Series([pd.NA], dtype=object), pd.Series([float("inf")]), pd.Series(["n/a"])])
def test_every_kind_of_missing_score_is_noticed(bad):
    games = pd.DataFrame({"status": ["final"], "homePoints": bad, "awayPoints": [5]})
    assert not schedule.scored(games).iloc[0] and schedule.decided(games).empty
    assert schedule.scored(games.assign(homePoints=pd.Series([0], dtype="Int64"))).iloc[0]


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


def test_too_few_days_give_no_margin_of_error():
    def results(days):
        return pd.DataFrame({"date": range(days), "home_win": [1, 0] * (days // 2), "ours": 0.6, "other": 0.5})

    assert compare(results(8), "ours", "other")["interval_95"] is None
    assert len(compare(results(10), "ours", "other")["interval_95"]) == 2


def test_only_sound_numbers_come_back_from_contributed_models(monkeypatch, tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import record as script

    from nocap.cbb import community
    monkeypatch.setattr(community, "names", lambda: ["good", "wild"])
    monkeypatch.setattr(community, "card", lambda name: {"id": f"cbb-{name}", "version": "0.1.0"})
    file = tmp_path / "contributed.csv"
    assert script.contributed_models(file) == []
    file.write_text("model,game_id,p,low,high\ncbb-good,1,0.7,0.6,0.8\ncbb-wild,1,7,0.6,0.8\ncbb-roster-ratings,1,0.7,0.6,0.8\n")
    found = script.contributed_models(file)
    assert [name for name, _, _ in found] == ["cbb-good", "cbb-wild"]  # it cannot speak for our models
    saved = record.predict_upcoming(pd.DataFrame([game(1, 5)]), {"cbb-team-ratings": RATINGS}, BASELINE, NOW, found)
    assert set(saved["model"]) == {"cbb-team-ratings", "cbb-home-rate", "cbb-good"}


def test_a_branch_we_cannot_reach_is_never_replaced_by_an_empty_one(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts" / "get_branch.sh"
    fake = tmp_path / "sleep"  # no need to wait between tries here
    fake.write_text("#!/bin/sh\n")
    fake.chmod(0o755)

    def copy(remote, branch, folder):
        env = os.environ | {"REMOTE": str(remote), "PATH": f"{tmp_path}:{os.environ['PATH']}"}
        return subprocess.run(["sh", script, branch, folder], cwd=tmp_path, env=env, capture_output=True).returncode

    def git(*command):
        subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *command], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q", "-b", "ratings", "home")
    (tmp_path / "home" / "nba.json").write_text("{}")
    git("-C", "home", "add", ".")
    git("-C", "home", "commit", "-qm", "x")
    assert copy(tmp_path / "home", "ratings", "out") == 0 and (tmp_path / "out" / "nba.json").exists()
    assert copy(tmp_path / "home", "record", "new") == 0 and (tmp_path / "new" / ".git").exists()
    assert copy(tmp_path / "nowhere", "ratings", "lost") == 1 and not (tmp_path / "lost").exists()
