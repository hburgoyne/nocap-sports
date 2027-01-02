"""Checking ranges on invented leagues where the true chance is known: that the check works, and that it tests what we serve."""

import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import league_ranges  # noqa: E402
import mlb_ranges  # noqa: E402

from nocap.engine import backtest, predictor  # noqa: E402


@pytest.fixture(scope="module")
def nfl():
    return league_ranges.invent("nfl", 0)


def test_right_ranges_pass_and_thin_ones_fail_even_when_shared_error_looks_right():
    tables, sums = zip(*(league_ranges.run(("nfl", "as claimed", seed, 1.0)) for seed in range(6)))
    found, thin = (np.mean([league_ranges.measure(t, kind)["inside"] for t in tables]) for kind in ("", "thin_"))
    total = sum(sums)
    assert found == pytest.approx(0.8, abs=0.05)
    assert thin < 0.55
    assert total["top"] / total["bottom"] == pytest.approx(1, abs=0.3)  # the check on real games cannot see that the range is thin


def test_the_true_chance_is_how_often_teams_win():
    for league in ("nba", "nhl", "cfb"):
        games = league_ranges.invent(league, 1)[0]
        assert games["home_win"].mean() == pytest.approx(games["truth"].mean(), abs=0.015)
        sure = games["truth"] > 0.7
        assert games["home_win"][sure].mean() == pytest.approx(games["truth"][sure].mean(), abs=0.03)


def test_later_results_change_no_earlier_range(nfl):
    games, conferences, rosters = nfl
    tested = league_ranges.seasons_of("nfl")[1]
    cut = games.loc[games["season"] == tested[0], "day"].min() + 50
    changed = games.assign(margin=games["margin"].where(games["day"] < cut, -games["margin"]))
    changed["home_win"] = (changed["margin"] > 0).astype(int)
    before, after = (league_ranges.ranges("nfl", (g, conferences, rosters))[0] for g in (games, changed))
    early = before["day"] <= cut
    columns = ["p", "low", "high"]
    assert early.sum() > 50
    np.testing.assert_allclose(before.loc[early, columns], after.loc[early, columns])
    assert not np.allclose(before.loc[~early, columns], after.loc[~early, columns])


@pytest.mark.parametrize("league", ["nba", "cfb"])
def test_the_ranges_we_check_are_the_ones_we_serve(league, monkeypatch):
    """The ratings of one morning, rounded and read as the hosted server does, give the same answers."""
    history = games, conferences, rosters = league_ranges.invent(league, 2)
    table, weights, s = league_ranges.ranges(league, history)
    season = league_ranges.seasons_of(league)[1][0]
    bowl = league == "cfb"  # a day of bowls, whose ranges get more doubt
    days = table.loc[(table["season"] == season) & (table["postseason"] == bowl), "day"]
    today = days.min() if bowl else days.min() + 60
    _, ratings = backtest.rate(games[games["day"] < today], conferences, rosters, s)
    ratings.move_to(today)
    doubt = league_ranges.about(league)[1]
    monkeypatch.setattr(predictor, "load", lambda path: {"home": weights[season][0], "gap": weights[season][1], "noise": s.noise, "drift": s.drift, "tired": s.tired, "bowls": doubt})
    day = date(2026, 12, 20) if bowl else date(2026, 11, 20)
    saved = {
        "model": "invented", "results_through": day.isoformat(),
        "teams": [{"id": t, "rating": round(ratings.rating[i], 2), "home_edge": round(ratings.home_edge(t), 2),
                   "last_played": (day - timedelta(days=int(today - ratings.last_played[t]))).isoformat() if t in ratings.last_played else None} for t, i in ratings.index.items()],
        "covariance": [[round(v, 2) for v in row[: i + 1]] for i, row in enumerate(ratings.spread)],
    }
    playing = table[table["day"] == today]
    assert len(playing) >= 3
    for game in playing.itertuples():
        p, (low, high), _ = predictor.matchup(game.home, game.away, day, not game.at_home, saved)
        assert (p, low, high) == pytest.approx((game.p, game.low, game.high), abs=0.002)


def test_baseball_ranges_hold_the_truth_with_any_number_of_named_starters():
    table, found = mlb_ranges.run((next(iter(mlb_ranges.WORLDS)), 0))
    ours = table[table["model"] == "mlb-runs-starters"]
    assert set(ours["case"]) == {"two named", "one named", "none named", "two named, ratings held for a month"}
    for _, part in ours.groupby("case"):
        assert league_ranges.measure(part)["inside"] == pytest.approx(0.8, abs=0.1)
    assert (found["starter_unnamed"] >= found["starter"]).all()
