"""Measuring how wide ranges should be, on an invented league where we know how wrong the ratings are."""

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ranges  # noqa: E402

from nocap.engine import backtest  # noqa: E402
from nocap.engine.ratings import Settings  # noqa: E402

TRUTH = Settings(noise=150, home=2, drift=0.1, keep=0.7, summer=30, turnover=0, newcomer=100, home_games=float("inf"))
SEASONS = range(2006, 2021)


@pytest.fixture(scope="module")
def history():
    """Every strength, and every change in it, is drawn just as TRUTH says."""
    rng, rows = np.random.default_rng(3), []
    strength = rng.normal(0, TRUTH.newcomer**0.5, 32)
    for season in range(2001, 2021):
        strength = TRUTH.keep * (strength - strength.mean()) + rng.normal(0, TRUTH.summer**0.5, 32)
        for week in range(14):
            strength = strength + rng.normal(0, (7 * TRUTH.drift) ** 0.5, 32)
            order = rng.permutation(32)
            for home, away in zip(order[:16], order[16:]):
                margin = strength[home] - strength[away] + TRUTH.home + rng.normal(0, TRUTH.noise**0.5)
                rows.append((season, season * 365 + 7 * week, home, away, 1, margin, int(margin > 0), False))
    games = pd.DataFrame(rows, columns=["season", "day", "home", "away", "at_home", "margin", "home_win", "postseason"])
    return games, {s: dict.fromkeys(range(32), "all") for s in games["season"].unique()}, {}


def fitted(history, settings):
    rated, _ = backtest.rate(*history, settings)
    return backtest.walk_forward(history[0], rated, SEASONS, settings.noise, 5)[1]


@pytest.mark.parametrize("claimed, answer", [(1, 1), (2, 0.5), (0.5, 2)])
def test_finds_how_far_a_range_is_from_the_truth(history, claimed, answer):
    settings = replace(TRUTH, **{name: claimed * getattr(TRUTH, name) for name in ("noise", "drift", "summer", "newcomer")})
    rows = ranges.products(history, settings, SEASONS, 28, fitted(history, settings))
    assert ranges.share(rows)[0] == pytest.approx(answer, rel=0.15)
    assert ranges.share(rows, "win_")[0] == pytest.approx(answer, rel=0.25)


def test_right_ranges_hold_the_right_share_of_win_totals(history):
    found = backtest.coverage(*history, fitted(history, TRUTH), TRUTH, SEASONS, start=0)
    assert found["inside_80_with_uncertainty"] == pytest.approx(0.8, abs=0.05)
