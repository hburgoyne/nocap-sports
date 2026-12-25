"""College basketball: ratings, predictions, and the daily ratings file."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from jsonschema import Draft202012Validator

from nocap.cbb import backtest, predictor
from nocap.cbb.predictor import predict_game
from nocap.cbb.ratings import Ratings, Settings

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 26, tzinfo=timezone.utc)
SOON = "2027-01-16T18:00:00-05:00"


def published(names, points=None, covariance=None):
    n = len(names)
    return {
        "season": 2027, "results_through": "2026-12-25",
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
    settings, seasons = Settings(), range(2015, 2018)
    rated, _ = backtest.rate(games, conferences, {}, settings)
    _, weights = backtest.walk_forward(games, rated, seasons, settings.noise)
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
    ("USC Upstate", "south-carolina-upstate"),
])
def test_school_names(asked, school):
    other = "Loyola Chicago"
    assert predict(asked, other)["event"]["participants"][0]["id"] == school


@pytest.mark.parametrize("asked", ["Loyola", "Miami RedHawks", "Toronto", ""])
def test_unclear_school_is_refused(asked):
    with pytest.raises(ValueError, match="No single"):
        predict(asked, "Michigan")


def test_other_seasons_and_same_team_are_refused():
    with pytest.raises(ValueError, match="season ending in 2027"):
        predict("Michigan", "USC", at="2027-11-16T18:00:00-05:00")
    with pytest.raises(ValueError, match="different"):
        predict("Michigan", "Michigan")


def test_missing_ratings_give_a_clear_error(monkeypatch):
    def offline(*_, **__):
        raise OSError

    monkeypatch.setattr(predictor, "_saved", {"at": 0.0, "ratings": None})
    monkeypatch.setattr(predictor.urllib.request, "urlopen", offline)
    with pytest.raises(ValueError, match="could not be downloaded"):
        predictor.current_ratings()
