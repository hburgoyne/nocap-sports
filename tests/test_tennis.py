"""Tennis: reading and updating the source's matches, predictions for two players, and the live record."""

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import archive  # noqa: E402
import league  # noqa: E402
import record as record_script  # noqa: E402

from nocap import acesapi  # noqa: E402
from nocap.catalog import NotCovered, current_season, season_name  # noqa: E402
from nocap.engine import record, schedule  # noqa: E402
from nocap.tennis import backtest, data, models, predictor  # noqa: E402
from nocap.tennis.ratings import Ratings  # noqa: E402

NOW = datetime(2027, 1, 20, 12, tzinfo=timezone.utc)
PLAYERS = {"1": "Ana Kovač", "2": "Bo Lind", "3": "Cy Marsh", "4": "Di Marsh", "5": "TBD"}


def match(number, day, a, b, sets=None, *, outcome="completed", clock="10:00", **more):
    """A match as the source sends it. `sets` is the final score in sets, for a match that is over."""
    won = sets and (a if sets[0] > sets[1] else b)
    games = [6 * mine + 3 * theirs for mine, theirs in (sets, sets[::-1])] if sets else [None, None]
    return {
        "match_id": str(number), "tournament_id": "9-2027", "tournament": "Australian Open", "season": 2027, "surface": "hard",
        "starts_at": clock and f"{day}T{clock}:00.000Z", "match_date": day, "draw": "main", "round": "Round 1", "round_order": number,
        "player1_id": a, "player1": PLAYERS[a], "player2_id": b, "player2": PLAYERS[b], "winner_id": won,
        "status": "final" if sets else "scheduled", "outcome": outcome if sets else None, "updated_at": f"{day}T12:00:00Z",
        "sets1": sets and sets[0], "sets2": sets and sets[1], "games1": games[0], "games2": games[1],
    } | more


PLAYED = [match(1, "2027-01-10", "1", "2", (3, 0)), match(2, "2027-01-12", "3", "1", (1, 3)), match(3, "2027-01-14", "2", "3", (3, 2)),
          match(4, "2027-01-16", "4", "1", (0, 3))]
NEXT = match(5, "2027-01-21", "1", "2")


@pytest.fixture
def season(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "RAW", tmp_path / "raw" / "tennis")
    monkeypatch.setattr(data, "FIRST_SEASON", 2027)
    monkeypatch.setattr(schedule, "PROBLEMS", tmp_path / "problems.txt")
    data.RAW.mkdir(parents=True)

    def save(matches, name="atp-2027"):
        (data.RAW / f"{name}.json").write_text(json.dumps(matches))
        data.names.cache_clear()
    yield save
    data.names.cache_clear()


@pytest.fixture
def publish(season, monkeypatch, tmp_path):
    def go(matches, now=NOW, tour="atp"):
        season(matches, f"{tour}-2027")
        monkeypatch.setattr(league, "datetime", type("Clock", (), {"now": staticmethod(lambda zone: now)}))
        league.publish_ratings(tour, tmp_path)
        return {tour: json.loads((tmp_path / f"{tour}-player-ratings.json").read_text())}
    return go


def ask(a, b, ratings, tour="atp", **more):
    return predictor.predict_match(a, b, tour=tour, now=NOW, ratings=ratings, **more)


def chances(answer):
    return {outcome["outcome"]: (outcome["probability"], *outcome["range_80"]) for outcome in answer["outcomes"]}


# ---------- reading ----------


@pytest.mark.parametrize("day, year", [((2026, 12, 20), 2026), ((2026, 12, 31), 2027), ((2027, 1, 1), 2027), ((2027, 11, 30), 2027)])
def test_late_december_opens_the_next_season(day, year):
    assert current_season("atp", date(*day)) == year and season_name("wta", year) == str(year)


def test_learns_only_from_completed_matches(season):
    season([*PLAYED, match(6, "2027-01-17", "2", "3", (1, 0), outcome="retired"), match(7, "2027-01-17", "2", "3", (0, 0), outcome="walkover"), NEXT])
    assert data.load("atp", [2027])["id"].tolist() == [1, 2, 3, 4]


def test_a_draw_that_still_waits_for_a_player_is_not_a_match(season):
    season([*PLAYED, match(6, "2027-01-21", "1", "5")])
    assert 6 not in data.read("atp", 2027)["id"].tolist()


def test_only_the_mens_grand_slam_main_draw_is_best_of_five(season):
    season([match(1, "2027-01-10", "1", "2"), match(2, "2027-01-10", "3", "4", draw="qualifying"), match(3, "2027-01-10", "3", "2", tournament="ASB Classic")])
    season([match(1, "2027-01-10", "1", "2")], "wta-2027")
    assert data.read("atp", 2027).set_index("id")["five"].to_dict() == {1: True, 2: False, 3: False}
    assert not data.read("wta", 2027)["five"].any()


def test_a_later_round_is_never_used_before_the_one_that_led_to_it(season):
    season([match(1, "2027-01-12", "1", "2", (3, 0)), match(2, "2027-01-11", "1", "3", (3, 0))])  # the second is misdated
    assert data.read("atp", 2027).set_index("id")["date"].to_dict() == {1: "2027-01-12", 2: "2027-01-12"}


def test_two_players_with_one_name_stay_apart(season):
    season([match(1, "2027-01-10", "1", "2", (3, 0)), match(2, "2027-01-10", "3", "4", (3, 0), player2="Ana Kovac")])
    assert data.names("atp") == {"1": "Ana Kovač (1)", "2": "Bo Lind", "3": "Cy Marsh", "4": "Ana Kovac (4)"}


def test_an_update_replaces_what_changed(season, monkeypatch):
    season(PLAYED, "atp-2027-01")
    season([*PLAYED, match(5, "2027-01-21", "1", "3"), match(6, "2027-01-22", "2", "4"), match(7, "2027-01-31", "2", "4")], "atp-2027-01")
    asked = []

    def answer(tour, first, last):
        asked.append((tour, first, last))
        return [PLAYED[3], NEXT | {"win_prob": {}}, match(7, "2027-02-01", "2", "4")]  # a replacement, a match called off, and one moved to another month
    monkeypatch.setattr(acesapi, "schedule", answer)
    data.refresh("atp", NOW)
    assert asked == [("atp", "2026-12-31", "2027-01-29")]
    table = data.read("atp", 2027).set_index("id")
    assert sorted(table.index) == [1, 2, 3, 4, 5, 7] and table.loc[5, "b"] == "2" and table.loc[7, "date"] == "2027-02-01"
    assert "win_prob" not in (data.RAW / "atp-2027-01.json").read_text()


def test_the_source_updated_last_wins(season):
    season([NEXT])
    season([match(5, "2027-01-21", "1", "2", (3, 1), updated_at="2027-01-22T00:00:00Z")], "atp-2027-01")
    assert data.read("atp", 2027)["status"].tolist() == ["final"]


def test_the_second_site_answers_when_the_first_fails(monkeypatch):
    monkeypatch.setenv("SPORTSDATAHQ_API_KEY", "x")
    monkeypatch.setenv("ACES_API_KEY", "y")

    def one(site, tool, body):
        if site == "SPORTSDATAHQ_API_KEY":
            raise OSError("down")
        return {"matches": [1]}, "400"
    monkeypatch.setattr(acesapi, "_ask_one", one)
    assert acesapi.schedule("wta", "2027-01-01", "2027-01-20") == [1]


def test_our_copy_stands_in_when_no_source_answers(season, publish, monkeypatch, capsys):
    content = json.dumps(PLAYED).encode()
    monkeypatch.setattr(archive, "saved", lambda folder: {
        name: [(NOW - timedelta(days=1), archive.hash_of(content), 1, name)] for name in ("atp-2027-01.json", "wta-2027-01.json", "odds-atp-1.json")})
    monkeypatch.setattr(archive, "unpack", lambda full, digest: content)
    monkeypatch.setattr(acesapi, "ask", lambda *_: (_ for _ in ()).throw(ValueError("secret")))
    archive.fill_tennis("atp", NOW)
    assert [path.name for path in data.RAW.iterdir()] == ["atp-2027-01.json"]
    assert "secret" not in capsys.readouterr().out
    ratings = publish(PLAYED)
    assert ratings["atp"]["old_inputs"] == {"schedule and results": "2027-01-19"} and schedule.PROBLEMS.exists()
    assert any("could not be brought up to date" in warning for warning in ask("Lind", "Cy Marsh", ratings)["warnings"])


# ---------- ratings ----------


def test_no_future_information(season):
    last = match(4, "2027-01-16", "4", "2", (0, 3))
    season([*PLAYED[:3], last])
    before, _ = backtest.rate(data.load("atp", [2027]), models.SETTINGS["atp"])
    season([*PLAYED[:2], match(3, "2027-01-14", "2", "3", (0, 3)), last])
    after, _ = backtest.rate(data.load("atp", [2027]), models.SETTINGS["atp"])
    pd.testing.assert_frame_equal(before[:3], after[:3])
    assert before["gap"][3] != after["gap"][3]


def test_one_days_results_wait_for_the_next(season):
    season([match(1, "2027-01-10", "1", "2", (3, 0)), match(2, "2027-01-10", "1", "3", (3, 0), clock="20:00", tournament_id="8-2027")])
    rated, _ = backtest.rate(data.load("atp", [2027]), models.SETTINGS["atp"])
    assert rated["gap"].tolist() == [0, 0]


def test_a_result_teaches_most_about_its_own_surface():
    ratings = Ratings(models.SETTINGS["atp"])
    ratings.update("a", "b", 0, "clay", 50)
    (clay, sure), (grass, unsure) = (ratings.compare("a", "b", 0, surface) for surface in ("clay", "grass"))
    assert clay > grass > 0 and sure < unsure
    assert ratings.compare("a", "b", 400, "clay")[1] > sure  # time adds doubt


# ---------- predictions ----------


def test_the_order_of_the_players_does_not_matter(publish):
    ratings = publish([*PLAYED, NEXT])
    one, other = ask("Ana Kovac", "Lind", ratings), ask("Bo Lind", "kovač", ratings)
    assert chances(one) == chances(other) and one["event"]["event_id"].split("-")[:3] == other["event"]["event_id"].split("-")[:3]
    assert one["outcomes"][0]["outcome"] == "ana-kovac" and one["outcomes"][0]["probability"] > 0.5
    assert one["inputs"] | {"ratings": ""} == {"surface": "hard", "best_of": 5, "on_schedule": True, "event": "Australian Open", "round": "Round 1", "ratings": ""}
    assert one["event"]["starts_at"] == "2027-01-21T05:00:00-05:00"


def test_five_sets_favor_the_better_player(publish):
    ratings = publish(PLAYED)
    three, five = (ask("Kovac", "Lind", ratings, surface="hard", best_of=best)["outcomes"][0]["probability"] for best in (3, 5))
    assert five > three > 0.5


@pytest.mark.parametrize("names, error, says", [
    (("Marsh", "Lind"), ValueError, "fits more than one"), (("Federer", "Lind"), NotCovered, "Federer"), (("Lind", "Bo Lind"), ValueError, "different"),
])
def test_refuses_unclear_names(publish, names, error, says):
    with pytest.raises(error, match=says):
        ask(*names, publish(PLAYED))


def test_finds_the_tour_and_refuses_a_mixed_match(publish):
    men = publish(PLAYED)
    women = publish([match(1, "2027-01-10", "1", "2", (2, 0), player1="Eva Novak", player2="Flo Oduya")], tour="wta")
    both = men | women
    assert ask("Novak", "Oduya", both, tour=None)["event"]["league"] == "WTA"
    assert ask("Kovac", "Lind", both, tour=None)["event"]["league"] == "ATP"
    with pytest.raises(NotCovered, match="not on the same tour"):
        ask("Novak", "Lind", both, tour=None)
    with pytest.raises(NotCovered, match="Nobody"):
        ask("Nobody", "Lind", both, tour=None)
    with pytest.raises(ValueError, match="more than one"):
        ask("Marsh", "Lind", both, tour=None)


def test_says_what_it_had_to_assume(publish):
    warnings = " ".join(ask("Lind", "Cy Marsh", publish(PLAYED))["warnings"])
    assert all(text in warnings for text in ("Not a real match", "do not know the surface", "best of three", "if the match is completed"))


def test_a_player_we_have_never_seen(publish):
    ratings = publish([*PLAYED[:3], match(6, "2027-01-21", "1", "4", clock=None)])
    answer = ask("Di Marsh", "Kovac", ratings)
    assert answer["outcomes"][0]["probability"] < 0.5 and any("newcomer" in warning for warning in answer["warnings"])
    assert any("start time is not set" in warning for warning in answer["warnings"])


@pytest.mark.parametrize("start, listed", [("2027-01-21T12:00:00+00:00", True), ("2027-01-22T10:00:00+00:00", True), ("2027-02-10T10:00:00+00:00", False)])
def test_a_given_start_finds_the_listed_match(publish, start, listed):
    assert ask("Kovac", "Lind", publish([*PLAYED, NEXT]), starts_at=start)["inputs"]["on_schedule"] == listed


def test_refuses_a_match_under_way(publish):
    with pytest.raises(NotCovered, match="already started"):
        ask("Kovac", "Lind", publish([*PLAYED, match(5, "2027-01-20", "1", "2", clock="11:00")]))


# ---------- the live record ----------


def test_the_record_saves_what_the_tool_says(publish, season, tmp_path, monkeypatch):
    ratings = publish([*PLAYED, NEXT, match(6, "2027-01-20", "3", "4", clock="12:30")])  # the second starts too soon
    monkeypatch.setattr(record_script, "datetime", type("Clock", (), {"now": staticmethod(lambda zone: NOW)}))
    record_script.main("atp", tmp_path, tmp_path / "record")
    saved = pd.read_csv(next((tmp_path / "record" / "atp" / "2027").glob("*.csv"))).set_index("model")
    assert saved["game_id"].unique().tolist() == [5] and saved.loc["atp-coin-flip", "home_win_probability"] == 0.5
    ours = saved.loc["atp-player-ratings", ["home_win_probability", "low_80", "high_80"]].tolist()
    assert ours == pytest.approx(chances(ask("Kovac", "Lind", ratings))["ana-kovac"], abs=0.0006)
    season([*PLAYED, match(5, "2027-01-21", "1", "2", (3, 1))])
    counts, missed = record.settle(saved.reset_index(), data.read_schedule("atp", 2027), timedelta(hours=1))
    assert len(counts) == 2 and missed == 0 and counts["home_win"].all()


@pytest.mark.parametrize("final, scored", [
    (match(5, "2027-01-21", "1", "2", (3, 1)), 1),
    (match(5, "2027-01-21", "2", "1", (1, 3)), 1),  # listed the other way around
    (match(5, "2027-01-22", "1", "2", (3, 1)), 1),  # rain
    (match(5, "2027-01-20", "1", "2", (3, 1), clock="12:40"), 0),  # started less than an hour after we saved it
    (match(5, "2027-01-21", "1", "2", (3, 1), clock=None), 0),  # no known start
    (match(5, "2027-01-21", "1", "2", (1, 0), outcome="retired"), 0),
    (match(5, "2027-01-21", "1", "3", (3, 1)), 0),  # a late replacement
    (match(5, "2027-01-21", "1", "2", status="live"), 0),
])
def test_scores_only_the_match_we_predicted(season, final, scored):
    season([*PLAYED, final])
    saved = pd.DataFrame([{"saved_at": NOW.isoformat(), "game_id": 5, "home": "ana-kovac", "away": "bo-lind", "home_id": 1, "away_id": 2,
                           "model": "atp-player-ratings", "version": "0.1.0", "home_win_probability": 0.7}])
    counts, _ = record.settle(saved, data.read_schedule("atp", 2027), timedelta(hours=1))
    assert len(counts) == scored and counts["home_win"].all()


@pytest.fixture
def days(season, monkeypatch):
    """Run the daily update on several days, each with what the source lists then, and save a prediction each time. Returns the record."""
    def go(*runs):
        season([])
        season([], "atp-2027-01")
        saved = []
        for now, listed in runs:
            now = datetime.fromisoformat(now).replace(tzinfo=timezone.utc)
            monkeypatch.setattr(acesapi, "schedule", lambda *_, listed=listed: listed)
            data.refresh("atp", now)
            table = data.read_schedule("atp", 2027)
            rated = {"atp-player-ratings": {"results_through": "2027-01-16"}}
            saved.append(record.predict_upcoming(table, rated, "atp-coin-flip", now, estimate=lambda *_: (0.7, (0.6, 0.8)), lead=timedelta(hours=1)))
        saved = pd.concat(saved)
        counts, missed = record.settle(saved, table, timedelta(hours=1))
        why = record.reasons(saved, table, counts, timedelta(hours=1))
        return sorted({f"{at:%d %H:%M}" for at in counts["saved_at"]}), missed, {k: n for part in why.values() for k, n in part.items() if n}
    return go


def final(day="2027-01-21", clock="10:00", a="1", b="2", number=5, **more):
    return match(number, day, a, b, (3, 1) if a == "1" else (1, 3), clock=clock, **more)


def ahead(day="2027-01-21", clock="10:00", b="2", number=5, **more):
    return match(number, day, "1", b, clock=clock, **{"round_order": 5, "round": "Round 2"} | more)


def over(*args, **more):
    return final(*args, **{"round_order": 5, "round": "Round 2"} | more)


TWENTIETH, MORNING, NEXT_DAY, AFTER = "2027-01-20T12:00", "2027-01-21T09:00", "2027-01-22T09:00", "2027-01-23T12:00"


@pytest.mark.parametrize("runs, counts, why", [
    # Nothing odd: the last prediction at least an hour ahead counts. Exactly an hour is enough, and a minute less is not.
    ([(TWENTIETH, [ahead()]), (MORNING, [ahead()]), (AFTER, [over()])], ["21 09:00"], {}),
    ([(TWENTIETH, [ahead()]), ("2027-01-21T09:01", [ahead()]), (AFTER, [over()])], ["20 12:00"], {}),
    # Moved earlier, and moved later before the first time had come
    ([(TWENTIETH, [ahead()]), (MORNING, [ahead()]), (AFTER, [over(clock="09:30")])], ["20 12:00"], {}),
    ([(TWENTIETH, [ahead()]), (MORNING, [ahead(clock="15:00")]), (AFTER, [over(clock="15:00")])], ["21 09:00"], {}),
    # Began, was suspended, and is listed again for the next day: what we save then never counts
    ([(TWENTIETH, [ahead()]), (NEXT_DAY, [ahead("2027-01-22", "11:00")]), (AFTER, [over("2027-01-22", "11:00")])], ["20 12:00"], {}),
    ([(TWENTIETH, [ahead("2027-01-22", "08:00")]), (NEXT_DAY, [ahead("2027-01-22", "11:00", status="live")]), ("2027-01-22T15:00", [ahead("2027-01-23", "11:00")]),
      ("2027-01-24T12:00", [over("2027-01-23", "11:00")])], ["20 12:00"], {}),
    # The same, under a new id, and when the first day never had a time
    ([(TWENTIETH, [ahead()]), (NEXT_DAY, [ahead("2027-01-22", "11:00", number=8)]), (AFTER, [over("2027-01-22", "11:00", number=8)])], [], {"not_predicted": 1, "no_longer_listed": 1}),
    ([(TWENTIETH, [ahead(clock=None)]), (NEXT_DAY, [ahead("2027-01-22", "11:00")]), (AFTER, [over("2027-01-22", "11:00")])], ["20 12:00"], {}),
    # Suspended twice: the first start still holds
    ([(TWENTIETH, [ahead()]), (NEXT_DAY, [ahead("2027-01-22", "11:00")]), ("2027-01-23T09:00", [ahead("2027-01-23", "11:00")]), ("2027-01-24T12:00", [over("2027-01-23", "11:00")])],
     ["20 12:00"], {}),
    # Another opponent is another match, even under the same id
    ([(TWENTIETH, [ahead()]), (NEXT_DAY, [ahead("2027-01-22", "11:00", b="3")]), (AFTER, [over("2027-01-22", "11:00", b="3")])], ["22 09:00"], {}),
    ([(TWENTIETH, [ahead()]), (AFTER, [over(b="3")])], [], {"different_matchup": 1}),
    # No proof of a start, a result that comes twice, and one still to come
    ([(TWENTIETH, [ahead()]), (AFTER, [over(clock=None)])], [], {"called_off_or_not_countable": 1}),
    ([(TWENTIETH, [ahead()]), (NEXT_DAY, [over()]), (AFTER, [over(updated_at="2027-01-23T12:00:00Z")])], ["20 12:00"], {}),
    ([(TWENTIETH, [ahead()]), (NEXT_DAY, [ahead()])], [], {"waiting": 1}),
])
def test_a_prediction_counts_only_if_play_had_surely_not_begun(days, runs, counts, why):
    found, missed, reasons = days(*runs)
    assert (found, reasons) == (counts, why)
    assert missed == sum(why.get(reason, 0) for reason in ("not_predicted", "predicted_too_late", "different_matchup"))


def test_the_tool_warns_if_a_match_may_have_begun(publish):
    moved = ahead("2027-01-21", "10:00") | {"earlier_start": "2027-01-19T10:00:00.000Z"}
    answer = ask("Kovac", "Lind", publish([*PLAYED, moved]))
    assert answer["event"]["starts_at"] == "2027-01-21T05:00:00-05:00" and any("may already have begun" in w for w in answer["warnings"])


@pytest.mark.parametrize("now, start", [
    (datetime(2027, 1, 20, 12, tzinfo=timezone.utc), "2027-01-21T02:00"), (datetime(2026, 12, 27, 12, tzinfo=timezone.utc), "2026-12-28T02:00"),
])
def test_the_tool_and_the_record_rate_players_on_the_same_day(publish, tmp_path, monkeypatch, now, start):
    """A start at 02:00 in universal time is still the evening before in New York. December's matches open the next season."""
    early = [match(n, f"{now - timedelta(days=9 - n):%Y-%m-%d}", a, b, sets) for n, a, b, sets in ((1, "1", "2", (3, 0)), (2, "3", "1", (1, 3)))]
    ratings = publish([*early, match(5, start[:10], "1", "2", clock=start[11:])], now)
    monkeypatch.setattr(record_script, "datetime", type("Clock", (), {"now": staticmethod(lambda zone: now)}))
    record_script.main("atp", tmp_path, tmp_path / "record")
    saved = pd.read_csv(next((tmp_path / "record" / "atp" / "2027").glob("*.csv"))).set_index("model")
    p, (low, high), _ = predictor.matchup("ana-kovac", "bo-lind", date.fromisoformat(start[:10]), "hard", True, ratings["atp"])
    eve = predictor.matchup("ana-kovac", "bo-lind", date.fromisoformat(start[:10]) - timedelta(days=1), "hard", True, ratings["atp"])
    assert saved.loc["atp-player-ratings", ["home_win_probability", "low_80", "high_80"]].tolist() == pytest.approx([p, low, high], abs=1e-5)
    assert high - low > eve[1][1] - eve[1][0]
    answer = predictor.predict_match("Kovac", "Lind", tour="atp", now=now, ratings=ratings)
    assert chances(answer)["ana-kovac"] == pytest.approx((p, low, high), abs=0.0006)


def test_results_a_day_late_are_not_missing(publish):
    late = match(6, "2027-01-19", "2", "3", clock="18:00")
    assert publish([*PLAYED, late])["atp"]["missing_results"] == 0
    assert publish([*PLAYED, late], NOW + timedelta(days=2))["atp"]["missing_results"] == 1


# ---------- how wide the ranges should be ----------


def test_the_error_check_finds_the_right_answer():
    """On an invented tour where the ratings' claims are true, the real error over the claimed one is about 1."""
    import numpy as np

    rng, settings = np.random.default_rng(0), models.Settings(noise=900, newcomer=200, start=0, drift=0, surface=20, surface_drift=0, win=0)
    skill = {str(p): (rng.normal(0, 200**0.5), *rng.normal(0, 20**0.5, 3)) for p in range(400)}
    rows = []
    for day in range(0, 60, 2):
        order = rng.permutation(400)
        for a, b in zip(order[:200], order[200:]):
            k = int(rng.integers(3))
            gap = sum(skill[str(a)][i] - skill[str(b)][i] for i in (0, k + 1))
            result = gap + rng.logistic(0, 30 * 3**0.5 / np.pi)
            rows.append((day, str(a), str(b), ("hard", "clay", "grass")[k], result, int(result > 0), False, 2020))
    table = pd.DataFrame(rows, columns=["day", "a", "b", "surface", "share", "home_win", "five", "season"])
    _, found = backtest.pairs(table, settings, {2020: [1.7, 0]}, [2020])
    assert found["top"].sum() / found["bottom"].sum() == pytest.approx(1, abs=0.15)
    assert found["win_top"].sum() / found["win_bottom"].sum() == pytest.approx(1, abs=0.3)


WEIGHTS = {2022: [1.7, 0], 2023: [1.7, 0]}


def table_of(*rows):
    return pd.DataFrame([(day, a, b, "hard", share, int(share > 0), False, season) for day, a, b, share, season in rows],
                        columns=["day", "a", "b", "surface", "share", "home_win", "five", "season"])


def test_later_seasons_cannot_reach_an_estimate_for_earlier_ones():
    def practice(result, **more):
        rows = table_of((0, "1", "2", 20, 2022), (5, "1", "3", 10, 2022), (8, "1", "2", result, 2023), (9, "3", "1", -result, 2023))
        return backtest.pairs(rows, models.SETTINGS["atp"], WEIGHTS, [2022], **more)[1]
    pd.testing.assert_frame_equal(practice(30), practice(-30))
    assert len(practice(30)) == 1 and len(practice(30, later_seasons=[2022, 2023])) == 5


def test_a_rematch_is_one_pair_whoever_is_listed_first():
    settings = models.SETTINGS["atp"]
    (_, one), (_, other) = (backtest.pairs(table_of((0, "1", "2", 20, 2022), (5, *later, 2022)), settings, WEIGHTS, [2022])
                            for later in (("1", "2", 30), ("2", "1", -30)))
    pd.testing.assert_frame_equal(one, other)
    each = settings.newcomer + settings.surface
    assert len(one) == 1 and one["bottom"][0] == pytest.approx((2 * each) ** 2)  # both players' shares, added before squaring


def test_ranges_hold_the_true_chance_on_an_invented_tour():
    """Knockouts where the ratings' own assumptions hold. experiments/tennis_ranges.py breaks them one at a time."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
    import tennis_ranges

    found = tennis_ranges.measure(tennis_ranges.ranges("atp", "as claimed")[0])
    assert found["inside"] == pytest.approx(0.8, abs=0.04) and abs(found["worse"] - found["better"]) < 0.06
