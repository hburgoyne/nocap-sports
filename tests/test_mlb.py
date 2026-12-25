"""Checks that run on made-up games, so they need no downloads."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from jsonschema import Draft202012Validator

from nocap.mlb import backtest, models, predictor
from nocap.mlb.ratings import Ratings, build_features

ROOT = Path(__file__).resolve().parents[1]
BEFORE = datetime(2027, 3, 1, tzinfo=timezone.utc)
START = "2027-04-01T19:10:00-07:00"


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
    prediction = predictor.predict_game("LAN", "SFN", START, "yamay001", model=model, now=BEFORE)
    schema = json.loads((ROOT / "public/schema/prediction.schema.json").read_text())
    Draft202012Validator(schema).validate(prediction)
    assert sum(o["probability"] for o in prediction["outcomes"]) == pytest.approx(1)


def test_prediction_says_what_is_missing():
    missing = predictor.predict_game("LAN", "SFN", START, "yamay001", now=BEFORE)["missing_inputs"]
    assert "away starting pitcher" in missing
    assert "home starting pitcher" not in missing


@pytest.mark.parametrize("change", [
    {"home": "XXX"}, {"away": "LAN"}, {"home_starter": "nobody"},
    {"starts_at": "2027-04-01T19:10:00"}, {"starts_at": "2026-04-01T19:10:00Z"},
])
def test_bad_requests_are_refused(change):
    request = {"home": "LAN", "away": "SFN", "starts_at": START, "now": BEFORE} | change
    with pytest.raises(ValueError):
        predictor.predict_game(**request)
