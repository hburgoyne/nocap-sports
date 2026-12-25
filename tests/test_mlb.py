"""Checks that run on made-up games, so they need no downloads."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from jsonschema import Draft202012Validator

from nocap.mlb import backtest, models, predictor, uncertainty
from nocap.mlb.backtest import build_features
from nocap.mlb.ratings import Ratings

ROOT = Path(__file__).resolve().parents[1]
BEFORE = datetime(2027, 3, 1, tzinfo=timezone.utc)
START = "2027-04-01T19:10:00-07:00"


def predict(**change):
    request = {"home": "Dodgers", "away": "Giants", "starts_at": START, "now": BEFORE}
    return predictor.predict_game(**request | change)


@pytest.fixture
def games():
    """Six teams, three seasons, with a doubleheader every few days."""
    rng = np.random.default_rng(1)
    rows = []
    for season in (2001, 2002, 2003):
        for day in range(60):
            order = rng.permutation(6)
            pairs = [(order[0], order[1]), (order[2], order[3]), (order[4], order[5])]
            if day % 5 == 0:
                pairs.append(pairs[0])
            for home, away in pairs:
                row = {"date": season * 10000 + 401 + day % 30 + 100 * (day // 30), "season": season}
                for side, team in (("home", home), ("away", away)):
                    row |= {side: f"T{team}", f"{side}_starter": f"p{team}{rng.integers(3)}"}
                    line = dict(ab=34, h=8, d=2, t=0, hr=1, hbp=0, bb=3, k=8, outs=27)
                    row |= {f"{side}_{k}": int(v + rng.integers(0, 3)) for k, v in line.items()}
                row["home_win"] = int(rng.random() < 0.54)
                row["known_on"] = row["date"]
                rows.append(row)
    return pd.DataFrame(rows).sort_values("date", kind="stable").reset_index(drop=True)


def scramble(games, rows):
    """Replace every result in `rows` with something extreme."""
    changed = games.copy()
    changed.loc[rows, "home_win"] = 1 - changed.loc[rows, "home_win"]
    for column in ("home_hr", "home_h", "away_k", "away_bb"):
        changed.loc[rows, column] += 9
    return changed


def test_no_future_information(games):
    """Changing results on or after a date must not change that date's features."""
    for date in games["date"].unique()[[20, 75, 140]]:
        original, _ = build_features(games)
        changed, _ = build_features(scramble(games, games["date"] >= date))
        same = games["date"] <= date
        pd.testing.assert_frame_equal(original[same], changed[same])
        assert not np.allclose(original[~same], changed[~same])


def test_suspended_game_counts_only_once_finished(games):
    game = 30
    finished = games["date"].unique()[25]
    assert finished > games.loc[game, "date"]
    games.loc[game, "known_on"] = finished
    original, _ = build_features(games)
    changed, _ = build_features(scramble(games, games.index == game))
    unknown = games["date"] <= finished
    pd.testing.assert_frame_equal(original[unknown], changed[unknown])
    assert not np.allclose(original[~unknown], changed[~unknown])


def test_walk_forward_never_fits_on_the_season_it_predicts(games):
    features, _ = build_features(games)
    first = backtest.walk_forward(games, features, [2002])
    flipped = games.copy()
    later = flipped["season"] >= 2002
    flipped.loc[later, "home_win"] = 1 - flipped.loc[later, "home_win"]
    second = backtest.walk_forward(flipped, features, [2002])
    names = [*models.MODELS, models.ENSEMBLE]
    pd.testing.assert_frame_equal(first[names], second[names])


def test_fit_recovers_known_weights():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(200_000, 1))
    y = rng.random(len(x)) < models.predict([0.2, 0.7], x)
    assert models.fit(x, y) == pytest.approx([0.2, 0.7], abs=0.02)


def test_scores_match_hand_calculation():
    result = backtest.score([0.8, 0.4], [1, 0])
    assert result["log_loss"] == pytest.approx(-(np.log(0.8) + np.log(0.6)) / 2, abs=1e-5)
    assert result["brier"] == pytest.approx((0.04 + 0.16) / 2)


def test_ratings_survive_saving(games):
    _, ratings = build_features(games)
    loaded = Ratings.from_dict(json.loads(json.dumps(ratings.to_dict(keep_weight=0))))
    before = ratings.features("T0", "T1", "p00", "p11")
    assert loaded.features("T0", "T1", "p00", "p11") == pytest.approx(before, abs=1e-3)


@pytest.mark.parametrize("model", [*models.MODELS, models.ENSEMBLE])
def test_prediction_matches_the_shared_format(model):
    prediction = predict(home_starter="yamay001", model=model)
    schema = json.loads((ROOT / "public/schema/prediction.schema.json").read_text())
    Draft202012Validator(schema).validate(prediction)
    home, away = prediction["outcomes"]
    assert home["probability"] + away["probability"] == pytest.approx(1)
    assert home["range_80"][0] < home["probability"] < home["range_80"][1]
    assert away["range_80"] == pytest.approx([1 - x for x in reversed(home["range_80"])])


@pytest.mark.parametrize("name", ["LAN", "LAD", "lad", "Dodgers", "Los Angeles Dodgers"])
def test_teams_go_by_many_names(name):
    assert predict(home=name)["outcomes"][0]["outcome"] == "LAN"


def test_every_abbreviation_is_a_real_team():
    assert set(predictor.ABBREVIATIONS.values()) <= set(predictor.TEAMS)


@pytest.mark.parametrize("name", ["yamay001", "Yamamoto", "yoshinobu yamamoto", "Yoshinobu Yamámoto"])
def test_pitchers_go_by_name_or_id(name):
    assert predict(home_starter=name)["inputs"] == {"home_starter": "Yoshinobu Yamamoto"}


def test_range_depends_on_starters_and_date():
    def width(**change):
        low, high = predict(**change)["outcomes"][0]["range_80"]
        return models.logit(high) - models.logit(low)

    assert width(home_starter="yamay001", away_starter="Logan Webb") < width()
    assert width() < width(starts_at="2027-08-01T19:10:00-07:00")


def test_uncertainty_method_finds_a_known_error():
    """Invent leagues where our error is known, and check that the method recovers it."""
    rng = np.random.default_rng(0)
    seasons = range(2000, 2040)
    team_var, starter_var = 0.026, 0.016  # through July. The team part doubles in August
    parts = []
    for season in seasons:
        team = rng.normal(0, team_var**0.5, 30)
        starter = rng.normal(0, starter_var**0.5, (30, 5))
        for month, growth in ((6, 1), (8, 2)):
            home, away = np.array([rng.permutation(30) for _ in range(80)]).reshape(-1, 2).T
            h, a = rng.integers(5, size=(2, len(home)))
            gap = growth**0.5 * (team[home] - team[away]) + starter[home, h] - starter[away, a]
            parts.append(pd.DataFrame({
                "date": season * 10000 + month * 100 + 1, "season": season, "home": home, "away": away,
                "home_starter": home * 10 + h, "away_starter": away * 10 + a,
                "home_win": (rng.random(len(gap)) < models.expit(gap)).astype(int), "model": 0.5,
                "runs": gap + rng.normal(0, 2, len(gap)),
            }))
    league = pd.concat(parts, ignore_index=True)
    wins = uncertainty.shared_misses(league, uncertainty.win_misses(league, "model"))
    runs = uncertainty.shared_misses(league, league["runs"])
    found = uncertainty.variances(wins, runs, seasons)
    assert found["team_through_july"] == pytest.approx(team_var, abs=0.012)
    assert found["team_from_august"] == pytest.approx(2 * team_var, abs=0.016)
    assert found["starter"] == pytest.approx(starter_var, abs=0.011)

    test = uncertainty.coverage(league, "model", dict.fromkeys(seasons, found))
    assert test["inside_80_with_uncertainty"] == pytest.approx(0.8, abs=0.04)


def test_prediction_says_what_is_missing():
    missing = predict(home_starter="yamay001")["missing_inputs"]
    assert "away starting pitcher" in missing
    assert "home starting pitcher" not in missing


@pytest.mark.parametrize("change, warning", [
    ({}, None),
    ({"starts_at": "2027-10-20T19:10:00-07:00"}, "postseason"),
    ({"model": "mlb-team-elo", "home_starter": "yamay001"}, "ignored"),
])
def test_warnings(change, warning):
    warnings = predict(**change)["warnings"]
    assert warnings == [] if warning is None else warning in warnings[0]


@pytest.mark.parametrize("change, message", [
    ({"home": "XXX"}, "No team"),
    ({"home": "New York"}, "more than one team"),
    ({"away": "LAD"}, "different teams"),
    ({"home_starter": "nobody"}, "leave him out"),
    ({"home_starter": "Lopez"}, "more than one starting pitcher"),
    ({"home_starter": "yamay001", "away_starter": "Yamamoto"}, "same pitcher"),
    ({"starts_at": "2027-04-01T19:10:00"}, "time zone"),
    ({"starts_at": "2026-04-01T19:10:00Z"}, "not started"),
    ({"starts_at": "2030-04-01T19:10:00Z"}, "too far"),
])
def test_bad_requests_say_what_is_wrong(change, message):
    with pytest.raises(ValueError, match=message):
        predict(**change)
