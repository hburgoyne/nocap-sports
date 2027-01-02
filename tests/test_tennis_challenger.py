"""The private tennis challenger: what it adds, what it saves, and which pairs count."""

from datetime import date, datetime, timedelta, timezone

import pandas as pd
import pytest
from test_archive import bucket  # noqa: F401
from test_tennis import NEXT, NOW, PLAYED, WEIGHTS, match, publish, season  # noqa: F401

import archive  # test_tennis adds scripts/ to the path
import challenger as script
import record as record_script

from nocap.tennis import backtest, challenger, data, models, predictor
from nocap.tennis.challenger import Memory

OURS, (NEW, WIDER) = "atp-player-ratings", challenger.names("atp")


@pytest.fixture
def clock(monkeypatch):
    def set_to(now):
        for module in (script, record_script):
            monkeypatch.setattr(module, "datetime", type("Clock", (datetime,), {"now": staticmethod(lambda zone: now)}))
    set_to(NOW)
    return set_to


# ---------- what it adds ----------


def test_a_break_is_more_than_60_days_and_a_newcomer_has_none():
    memory = Memory()
    memory.learn("1", "2", 100, True)
    assert memory.features("1", "3", 160) == [0, 0] and memory.features("1", "3", 161) == [1, 0] and memory.features("3", "1", 161) == [-1, 0]


def test_past_meetings_count_from_either_side():
    memory = Memory()
    for day, won in enumerate((True, True, False, True)):
        memory.learn("1", "2", day, won)
    one, other = memory.features("1", "2", 5), memory.features("2", "1", 5)
    assert one[1] == pytest.approx(1.0986, abs=1e-4) and other[1] == -one[1]


def test_the_extra_doubt_fades_with_each_match_back_and_then_ends():
    memory, size = Memory(), lambda day: challenger.extra(memory, "1", day, "atp")
    memory.learn("1", "2", 0, True)
    assert size(60) == 0
    found = []
    for day in range(100, 108):
        found.append(size(day))
        memory.learn("1", "9", day, True)
    first, left = challenger.RETURN["atp"]
    assert found == pytest.approx([first * left**n for n in range(challenger.MATCHES_BACK)] + [0, 0])


def forecast(ratings, matches, a="1", b="2", day=date(2027, 4, 1), five=False):
    names = {"1": "ana-kovac", "2": "bo-lind", "3": "cy-marsh", "4": "di-marsh"}
    return challenger.forecast(names[a], names[b], (a, b), day, "hard", five, ratings["atp"], challenger.remember(matches))


def test_swapping_the_players_swaps_both_answers(publish):
    ratings = publish([*PLAYED, NEXT])
    one, other = (forecast(ratings, data.load("atp", [2027]), *pair) for pair in (("1", "2"), ("2", "1")))
    for name in (NEW, WIDER):
        p, low, high = one[name]
        assert other[name] == pytest.approx((1 - p, 1 - high, 1 - low)) and low < p < high


def test_the_wider_range_keeps_the_published_probability(publish):
    ratings = publish([*PLAYED, NEXT])
    for day in (date(2027, 1, 21), date(2027, 4, 1)):
        p, (low, high), _ = predictor.matchup("ana-kovac", "bo-lind", day, "hard", False, ratings["atp"])
        found = forecast(ratings, data.load("atp", [2027]), day=day)[WIDER]
        assert found[0] == pytest.approx(p)
        assert (found[1] < low and found[2] > high) if day.month == 4 else found[1:] == pytest.approx((low, high))


def test_later_results_cannot_change_what_was_known(season):
    season([*PLAYED, match(6, "2027-01-19", "1", "2", (3, 0))])
    before = challenger.remember(data.load("atp", [2027]).iloc[:-1]).features("1", "2", 7000)
    season([*PLAYED, match(6, "2027-01-19", "1", "2", (0, 3))])
    assert challenger.remember(data.load("atp", [2027]).iloc[:-1]).features("1", "2", 7000) == before


# ---------- what it saves ----------


def files(bucket):
    return [name for name in bucket if name.startswith(script.FOLDER)]


def test_saves_what_the_public_record_saves_beside_the_private_forecasts(publish, bucket, clock, tmp_path):
    publish([*PLAYED, NEXT, match(6, "2027-01-20", "3", "4", clock="12:30")])  # the second starts too soon
    record_script.main("atp", tmp_path, tmp_path / "record")
    public = pd.read_csv(next((tmp_path / "record" / "atp" / "2027").glob("*.csv"))).set_index("model")
    script.save("atp", tmp_path)
    saved = pd.read_csv(next((archive.RAW / script.FOLDER).glob("*.csv"))).set_index("model")
    assert set(saved.index) == {OURS, NEW, WIDER} and set(saved["game_id"]) == {5} and saved["saved_at"].nunique() == 1
    columns = ["home_win_probability", "low_80", "high_80"]
    assert saved.loc[OURS, columns].tolist() == pytest.approx(public.loc[OURS, columns].tolist(), abs=1e-5)
    assert {"atp-breaks-and-meetings", "atp-wider-after-breaks"}.isdisjoint(public.index)  # nothing private gets out
    assert saved.loc[NEW, ["home_id", "event_id", "surface", "listing_updated_at", "results_through"]].tolist() == [1, "9-2027", "hard", NEXT["updated_at"], "2027-01-16"]


def test_a_retry_adds_a_copy_and_changes_nothing_saved(publish, bucket, clock, tmp_path):
    publish([*PLAYED, NEXT])
    script.save("atp", tmp_path)
    first = dict(bucket)
    script.save("atp", tmp_path)  # the same moment, so the same file
    assert bucket == first
    clock(NOW + timedelta(hours=1))
    script.save("atp", tmp_path)
    assert len(files(bucket)) == 2 and first.items() <= bucket.items()


def test_a_broken_challenger_still_saves_the_published_forecast_and_says_so(publish, bucket, clock, tmp_path, monkeypatch, capsys):
    publish([*PLAYED, NEXT])
    monkeypatch.setattr(challenger, "forecast", lambda *_: 1 / 0)
    with pytest.raises(ValueError, match="No forecast from"):
        script.save("atp", tmp_path)
    assert "ZeroDivisionError" in capsys.readouterr().out and len(files(bucket)) == 1


def test_refuses_results_that_are_not_the_ones_the_ratings_used(publish, season, bucket, clock, tmp_path):
    publish([*PLAYED, NEXT])
    season([*PLAYED, match(6, "2027-01-19", "3", "4", (3, 0)), NEXT])
    with pytest.raises(ValueError, match="not the ones"):
        script.save("atp", tmp_path)


def test_the_workflow_runs_it_after_everything_public():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "daily.yml").read_text()
    step = text[text.index("id: challenger"):]
    assert text.index("git push -q \"$REMOTE\" record") < text.index("id: challenger") and "continue-on-error: true" in step[:500]


# ---------- which pairs count ----------


def saved_at(hour, p=0.7, new=0.6, models_=(OURS, NEW, WIDER), number=5, b=2):
    chances = {OURS: p, NEW: new, WIDER: p}
    return pd.DataFrame([{"saved_at": (NOW + timedelta(hours=hour)).isoformat(), "game_id": number, "home": "ana-kovac", "away": "bo-lind", "home_id": 1, "away_id": b,
                          "model": name, "version": "0.1.0", "home_win_probability": chances[name], "event_id": "9-2027", "main": True, "surface": "hard"} for name in models_])


def paired(season, saved, *listed):
    season([*PLAYED, *listed])
    table, why = script.pairs(pd.concat(saved, ignore_index=True), data.read_schedule("atp", 2027), "atp")
    return [(row[OURS], row[NEW]) for _, row in table.iterrows()], why


DONE = match(5, "2027-01-21", "1", "2", (3, 1))  # 22 hours after NOW


def test_the_last_run_in_time_counts_for_both(season):
    found, _ = paired(season, [saved_at(0), saved_at(21, 0.72, 0.62), saved_at(21.5, 0.9, 0.9)], DONE)
    assert found == [(0.72, 0.62)]  # exactly an hour before the start is enough, and 30 minutes is not


def test_forecasts_from_different_runs_are_never_paired(season):
    found, why = paired(season, [saved_at(0), saved_at(5, 0.8, models_=(OURS,))], DONE)
    assert found == [(0.7, 0.6)] and why["unpaired_forecasts"] == 1
    found, why = paired(season, [saved_at(0, models_=(OURS,)), saved_at(5, models_=(NEW,))], DONE)
    assert found == [] and why["unpaired_forecasts"] == 2


@pytest.mark.parametrize("listed", [
    match(5, "2027-01-21", "1", "3", (3, 1)),  # another opponent
    match(5, "2027-01-21", "1", "2", (1, 0), outcome="retired"),
    match(5, "2027-01-21", "1", "2", (3, 1), clock=None),  # no known start
    match(5, "2027-01-22", "1", "2", (3, 1), earlier_start="2027-01-20T12:30:00.000Z"),  # had begun, and was suspended
    match(5, "2027-01-21", "1", "2"),  # still to come
])
def test_the_public_records_rules_decide_what_counts(season, listed):
    assert paired(season, [saved_at(0)], listed)[0] == []


def test_a_new_version_of_either_model_is_not_mixed_in(season):
    changed = saved_at(5)
    changed.loc[changed["model"] == OURS, "version"] = "0.2.0"
    assert paired(season, [saved_at(0), changed], DONE)[0] == [(0.7, 0.6)]


def test_no_scores_before_the_review_date(publish, season, bucket, clock, tmp_path, capsys):
    publish([*PLAYED, NEXT])
    script.save("atp", tmp_path)
    season([*PLAYED, DONE])
    for path in (archive.RAW / script.FOLDER).glob("*"):
        path.unlink()  # so that the report has to restore it
    script.report("atp", NOW + timedelta(days=5))
    early = capsys.readouterr().out
    assert "1 finished main-draw" in early and "No scores before" in early and "log_loss" not in early
    script.report("atp", datetime.fromisoformat(script.REVIEWS[0]).replace(tzinfo=timezone.utc))
    assert "log_loss" in capsys.readouterr().out


def test_each_pair_names_the_player_it_shares():
    from test_tennis import table_of

    _, found = backtest.pairs(table_of((0, "1", "2", 20, 2022), (3, "3", "1", 5, 2022), (5, "2", "1", 9, 2022)), models.SETTINGS["atp"], WEIGHTS, [2022])
    assert found.set_index(["match", "later"])["player"].fillna("both").to_dict() == {(0, 1): "1", (0, 2): "both", (1, 2): "1"}
