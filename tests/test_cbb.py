"""College basketball: ratings, predictions, and the daily ratings file."""

import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from jsonschema import Draft202012Validator

from nocap.engine import backtest, predictor, schedule
from nocap.engine.ratings import Ratings, Settings
from nocap.cbb import data
from nocap.cbb.models import SETTINGS
from nocap.cbb.predictor import LEAGUE, predict_game

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 26, tzinfo=timezone.utc)
SOON = "2027-01-16T18:00:00-05:00"
TEAM_ONLY = SETTINGS["cbb-team-ratings"]


def published(names, points=None, covariance=None):
    n = len(names)
    return {
        "model": "cbb-roster-ratings", "season": 2027, "results_through": "2026-12-25",
        "teams": [{"id": predictor.slug(x), "name": x, "rating": (points or [0] * n)[i]} for i, x in enumerate(names)],
        "covariance": covariance or [[8.0 if i == j else 0.0 for j in range(i + 1)] for i in range(n)],
    }


SCHOOLS = ["Miami", "Miami (OH)", "Michigan", "Michigan State", "North Carolina", "North Carolina A&T",
           "St. John's", "Saint Mary's", "Loyola Chicago", "Loyola Maryland", "USC", "South Carolina Upstate"]


def predict(home, away, ratings=None, **more):
    return predict_game(home, away, more.pop("at", SOON), now=NOW, ratings=ratings or published(SCHOOLS), **more)


def league(seasons=range(2005, 2018), teams=40, seed=1):
    """A made-up league that follows the model's own assumptions."""
    rng, s, rows = np.random.default_rng(seed), Settings(), []
    skill = rng.normal(0, 7, teams)
    for season in seasons:
        skill = s.keep * skill + rng.normal(0, np.sqrt(s.summer), teams)
        for day in range(60):
            for home, away in rng.permutation(teams).reshape(-1, 2)[:10]:
                margin = round(skill[home] - skill[away] + s.home + rng.normal(0, np.sqrt(s.noise))) or 1
                rows.append((season * 1000 + day, (season - 2000) * 365 + day, season, home, away, 1, margin))
    games = pd.DataFrame(rows, columns=["date", "day", "season", "home", "away", "at_home", "margin"])
    games["home_win"] = (games["margin"] > 0).astype(int)
    games["postseason"] = False
    return games, {season: dict.fromkeys(range(teams), "A") for season in seasons}


def test_no_future_information():
    games, conferences = league(range(2005, 2008))
    before, _ = backtest.rate(games, conferences, {})
    cut = games["day"].median()
    changed = games.assign(margin=games["margin"].where(games["day"] < cut, -games["margin"]))
    after, _ = backtest.rate(changed, conferences, {})
    same_day_or_earlier = games["day"] <= cut
    pd.testing.assert_frame_equal(before[same_day_or_earlier], after[same_day_or_earlier])
    assert not np.allclose(before["gap"], after["gap"])


def test_ranges_hold_when_the_answer_is_known():
    games, conferences = league()
    settings, seasons = TEAM_ONLY, range(2015, 2018)  # every made-up team has the same home advantage
    rated, _ = backtest.rate(games, conferences, {}, settings)
    _, weights = backtest.walk_forward(games, rated, seasons, settings.noise, 10)
    found = backtest.coverage(games, conferences, {}, weights, settings, seasons, start=0)
    assert found["win_totals"] == 120
    assert 0.7 < found["inside_80_with_uncertainty"] < 0.92
    assert found["inside_80_luck_only"] < found["inside_80_with_uncertainty"]


def test_shared_opponents_make_teams_easier_to_compare():
    ratings = Ratings()
    ratings.start_season(2027, dict.fromkeys("abcd", "A"), {})
    ratings.move_to(1)
    for _ in range(5):
        ratings.update("a", "c", 1, 5)
        ratings.update("b", "c", 1, 5)
    assert ratings.compare("a", "b")[1] < ratings.compare("a", "d")[1]


def roster(back=0.5, arrived=0.0, skill_back=0.0, skill_new=0.0, old="b"):
    return {"back": back, "from": {old: arrived} if arrived else {}, "skill_back": skill_back, "skill_new": skill_new}


def test_better_rosters_start_higher_and_turnover_widens_the_range():
    ratings = Ratings()
    ratings.start_season(2026, dict.fromkeys("abcd", "A"), {})
    ratings.start_season(2027, dict.fromkeys("abcd", "A"), {
        "a": roster(back=0.9), "b": roster(back=0.1), "c": roster(arrived=0.5), "d": roster(back=0.5, skill_back=5),
    })
    points = dict(zip(ratings.index, ratings.rating))
    assert points["a"] > points["b"] and points["c"] > 0 and points["d"] > 0
    assert sum(points.values()) == pytest.approx(0)
    assert ratings.spread[1, 1] > ratings.spread[0, 0]


def test_players_from_better_teams_are_worth_more():
    ratings = Ratings(replace(Settings(), keep=1.0))
    ratings.start_season(2026, dict.fromkeys("abcd", "A"), {})
    ratings.rating[:] = [20, -20, 0, 0]
    ratings.start_season(2027, dict.fromkeys("abcd", "A"), {
        "a": roster(), "b": roster(), "c": roster(arrived=0.5, old="a"), "d": roster(arrived=0.5, old="b"),
    })
    assert ratings.rating[2] - ratings.rating[3] == pytest.approx(Settings().origin * 0.5 * 40)


def test_home_edge_is_earned_slowly_and_only_at_home():
    ratings = Ratings()
    ratings.start_season(2027, dict.fromkeys("ab", "A"), {})
    ratings.update("a", "b", 0, 30)
    assert ratings.home_edge("a") == 0
    ratings.update("a", "b", 1, 40)
    assert 0 < ratings.home_edge("a") < 1
    assert Ratings(TEAM_ONLY).home_edge("a") == 0


def test_home_edge_reaches_the_prediction():
    rated = published(SCHOOLS)
    usual = predict("USC", "Michigan", rated)["outcomes"][0]["probability"]
    rated["teams"][SCHOOLS.index("USC")]["home_edge"] = 2
    assert predict("USC", "Michigan", rated)["outcomes"][0]["probability"] > usual
    assert predict("Michigan", "USC", rated)["outcomes"][1]["probability"] == pytest.approx(1 - usual)
    assert predict("USC", "Michigan", rated, neutral_site=True)["outcomes"][0]["probability"] == 0.5


def test_roster_facts(monkeypatch, tmp_path):
    def row(player, team, minutes, net):
        return {"athleteId": player, "teamId": team, "minutes": minutes, "netRating": net}

    minutes = [row(1, "a", 600, 10), row(2, "a", 400, 0), row(3, "b", 500, 200), row(4, "b", 500, 0), row(5, "b", 0, None)]
    listed = [{"teamId": "a", "players": [{"id": 1}, {"id": 3}, {"id": 9}]}, {"teamId": "b", "players": []}]
    (tmp_path / "2026-minutes.json").write_text(json.dumps(minutes))
    (tmp_path / "2027-rosters.json").write_text(json.dumps(listed))
    monkeypatch.setattr(data, "RAW", tmp_path)
    facts = data.rosters(2027, ["a", "b"])
    assert set(facts) == {"a"}  # no roster, no facts
    assert facts["a"]["back"] == 0.6 and facts["a"]["from"] == {"b": 0.5}
    assert facts["a"]["skill_back"] == pytest.approx(0.6 * 4)
    assert facts["a"]["skill_new"] == pytest.approx(0.5 * 20)  # 200 counts as 40


def test_prediction_matches_the_shared_format():
    result = predict("Michigan", "Miami (OH)", published(SCHOOLS, [0, 0, 10] + [0] * 9))
    schema = json.loads((ROOT / "public/schema/prediction.schema.json").read_text())
    Draft202012Validator(schema).validate(result)
    home, away = result["outcomes"]
    assert home["outcome"] == "michigan" and home["probability"] > 0.7
    assert home["probability"] + away["probability"] == pytest.approx(1)
    assert home["range_80"][0] < home["probability"] < home["range_80"][1]


def test_neutral_site_is_even_for_equal_teams():
    assert predict("USC", "Michigan", neutral_site=True)["outcomes"][0]["probability"] == 0.5
    assert predict("USC", "Michigan")["outcomes"][0]["probability"] > 0.55


def test_range_depends_on_the_matchup_and_grows_with_time():
    def width(result):
        low, high = result["outcomes"][0]["range_80"]
        return high - low

    known = published(["A", "B", "C"], covariance=[[8.0], [6.0, 8.0], [0.0, 0.0, 8.0]])
    close = width(predict("A", "B", known, neutral_site=True))
    apart = width(predict("A", "C", known, neutral_site=True))
    later = width(predict("A", "B", known, neutral_site=True, at="2027-03-20T18:00:00-05:00"))
    assert close < apart and close < later
    assert width(predict("C", "A", known, neutral_site=True)) == pytest.approx(apart)


@pytest.mark.parametrize("asked, school", [
    ("Miami", "miami"), ("Miami Ohio", "miami-oh"), ("Michigan St.", "michigan-state"),
    ("UNC", "north-carolina"), ("Saint Johns", "st-johns"), ("St. Mary's", "saint-marys"),
    ("USC Upstate", "south-carolina-upstate"), ("University of Michigan", "michigan"),
])
def test_school_names(asked, school):
    other = "Loyola Chicago"
    assert predict(asked, other)["event"]["participants"][0]["id"] == school


@pytest.mark.parametrize("asked", ["Loyola", "Miami RedHawks", "Toronto", ""])
def test_unclear_school_is_refused(asked):
    with pytest.raises(ValueError, match="No single"):
        predict(asked, "Michigan")


def test_other_seasons_and_same_team_are_refused():
    with pytest.raises(ValueError, match="2026-27 season"):
        predict("Michigan", "USC", at="2027-11-16T18:00:00-05:00")
    with pytest.raises(ValueError, match="different"):
        predict("Michigan", "Michigan")


def test_missing_ratings_give_a_clear_error(monkeypatch):
    def offline(*_, **__):
        raise OSError

    monkeypatch.setattr(LEAGUE, "saved", None)
    monkeypatch.setattr(predictor.urllib.request, "urlopen", offline)
    with pytest.raises(ValueError, match="could not be downloaded"):
        LEAGUE.current_ratings()


def scheduled(neutral=False, **more):
    game = {"home": "michigan", "away": "usc", "starts_at": "2026-12-29T14:00:00-05:00", "neutral_site": neutral, "time_set": True}
    return published(SCHOOLS) | {"upcoming": [game], "updated_at": "2026-12-25T15:00:00+00:00"} | more


def test_two_names_find_the_next_game_and_who_is_at_home():
    result = predict("USC", "Michigan", scheduled(), at=None)
    assert result["event"]["participants"][0]["id"] == "michigan"
    assert result["event"]["starts_at"].startswith("2026-12-29T14:00")
    assert result["inputs"]["on_schedule"] and not result["warnings"] and result["missing_inputs"] == ["injuries", "lineups"]
    assert predict("USC", "Michigan", scheduled(neutral=True), at=None)["inputs"]["neutral_site"]


def test_the_published_schedule_covers_the_next_week():
    def game(number, start, status="scheduled", tbd=False):
        return {"id": number, "startDate": start, "status": status, "startTimeTbd": tbd, "neutralSite": False,
                "homeTeam": "Miami (OH)", "awayTeam": "USC"}

    games = [game(1, "2026-12-30T03:00:00.000Z"), game(2, "2027-01-20T03:00:00.000Z"),
             game(3, "2026-12-27T03:00:00.000Z", "postponed"), game(4, "2026-12-31T05:00:00.000Z", tbd=True)]
    first, second = schedule.upcoming(pd.DataFrame(games), NOW)
    assert first == {"home": "miami-oh", "away": "usc", "starts_at": "2026-12-29T22:00:00-05:00",
                     "neutral_site": False, "time_set": True}
    assert not second["time_set"]


def test_games_that_are_not_on_the_schedule_are_flagged():
    made_up = predict("USC", "Miami", scheduled(), at=None)
    assert made_up["warnings"][0].startswith("Not a real game") and not made_up["inputs"]["on_schedule"]
    assert "not on the schedule" in predict("USC", "Miami", scheduled(), at="2026-12-29T14:00:00-05:00")["warnings"][0]
    other_day = predict("Michigan", "USC", scheduled(), at="2026-12-31T14:00:00-05:00")["warnings"][0]
    assert "not on the schedule" in other_day and "2026-12-29" in other_day
    assert "no schedule for this date" in predict("USC", "Miami", scheduled())["warnings"][0]


def test_one_moment_gives_one_answer_however_it_is_written():
    eastern = predict("Michigan", "USC", scheduled(), at="2026-12-29T14:00:00-05:00")
    assert predict("Michigan", "USC", scheduled(), at="2026-12-29T19:00:00Z") == eastern


def test_the_schedule_corrects_a_wrong_time():
    result = predict("Michigan", "USC", scheduled(), at="2026-12-29T19:00:00-05:00")
    assert result["event"]["starts_at"].startswith("2026-12-29T14:00") and "2026-12-29 14:00" in result["warnings"][0]


def test_a_game_under_way_is_refused():
    late = datetime(2026, 12, 29, 20, tzinfo=timezone.utc)
    for at in (None, "2026-12-29T15:30:00-05:00"):
        with pytest.raises(ValueError, match="already started"):
            predict_game("Michigan", "USC", at, now=late, ratings=scheduled())
    assert predict_game("Michigan", "USC", now=late + timedelta(hours=12), ratings=scheduled())["warnings"]


def test_a_game_with_no_time_yet_lasts_all_day():
    ratings, morning = scheduled(), datetime(2026, 12, 29, 13, tzinfo=timezone.utc)
    ratings["upcoming"][0] |= {"starts_at": "2026-12-29T00:00:00-05:00", "time_set": False}
    assert "Trust only the date" in predict("Michigan", "USC", ratings, at=None)["warnings"][0]
    assert "may have started" in predict_game("Michigan", "USC", now=morning, ratings=ratings)["warnings"][-1]
    evening = predict_game("Michigan", "USC", "2026-12-29T20:00:00-05:00", now=morning, ratings=ratings)
    assert evening["inputs"]["on_schedule"] and evening["event"]["starts_at"].startswith("2026-12-29T20:00")
    listed = pd.DataFrame([{"startDate": "2026-12-29T05:00:00Z", "status": "scheduled", "startTimeTbd": tbd, "neutralSite": False,
                            "homeTeam": "USC", "awayTeam": "Miami", "id": 1} for tbd in (True, False)])
    assert [game["time_set"] for game in schedule.upcoming(listed, morning)] == [False]


def test_a_wrong_site_is_flagged():
    at = "2026-12-29T14:00:00-05:00"
    assert "Michigan's home" in predict("USC", "Michigan", scheduled(), at=at)["warnings"][0]
    assert not predict("Michigan", "USC", scheduled(), at=at)["warnings"]
    assert not predict("USC", "Michigan", scheduled(neutral=True), at=at)["warnings"]


def test_old_ratings_are_flagged_and_a_break_in_the_schedule_is_not():
    quiet = predict("USC", "Michigan", scheduled(results_through="2026-12-20"), at=None)
    assert not quiet["warnings"] and "2026-12-20" in quiet["inputs"]["ratings"]
    late = (NOW - timedelta(days=2)).isoformat()
    assert "missed their daily update" in predict("USC", "Michigan", scheduled(updated_at=late), at=None)["warnings"][0]


def test_notices_a_source_that_stops_adding_results():
    def games(*rows):
        return pd.DataFrame(rows, columns=["startDate", "status"]).assign(homePoints=80, awayPoints=70)

    old, late, tonight = "2026-12-22T20:00:00Z", "2026-12-24T20:00:00Z", "2026-12-25T23:00:00Z"
    assert schedule.missing_results(games((old, "final"), (late, "scheduled"), (late, "in_progress"), (tonight, "scheduled")), NOW) == 2
    assert schedule.missing_results(games((old, "scheduled"), (late, "final"), (tonight, "scheduled")), NOW) == 0  # one stray game
    assert schedule.missing_results(games((old, "final"), (late, "postponed")), NOW) == 0
    assert schedule.missing_results(games((old, "scheduled"), (late, "scheduled")), NOW) == 2  # none since the season began

    warned = predict("USC", "Michigan", scheduled(missing_results=2), at=None)["warnings"]
    assert "2 games that should be over have no result" in warned[0]
    assert not predict("USC", "Michigan", scheduled(missing_results=0), at=None)["warnings"]


def test_details_explain_the_number():
    rated = published(SCHOOLS, [0, 0, 10] + [0] * 9)
    details = predict("Michigan", "USC", rated, neutral_site=True)["details"]
    assert details["expected_home_margin"] == 10 and details["home_advantage_points"] == 0
    assert details["team_ratings"] == {"michigan": 10, "usc": 0}
    assert details["typical_rating_error"] == pytest.approx(4.1, abs=0.2)


def test_tired_legs_count_only_the_day_after_a_game():
    ratings = Ratings(replace(Settings(), tired=2.0))
    ratings.start_season(2027, dict.fromkeys("abc", "A"), {})
    ratings.move_to(1)
    ratings.update("a", "b", 0, 5)
    ratings.move_to(2)
    assert ratings.edge("a", "c", 0) == -2 and ratings.edge("c", "a", 0) == 2 and ratings.edge("a", "b", 0) == 0
    ratings.move_to(3)
    assert ratings.edge("a", "c", 0) == 0
