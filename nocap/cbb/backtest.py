"""Walk-forward testing for college basketball: rate, predict, then learn from each day."""

import numpy as np
import pandas as pd

from nocap.cbb import model
from nocap.cbb.ratings import Ratings, Settings
from nocap.stats import Z80, fit_logistic

FIT_SEASONS = 10
MODELS = ["cbb-home-rate", "cbb-team-ratings"]


def rate(games, conferences, returning, settings=Settings()):
    """Expected margin and its variance for every game, from results before that day.

    """
    ratings, rows = Ratings(settings), []
    for (season, day), today in games.groupby(["season", "day"], sort=True):
        ratings.start_season(season, conferences[season], returning.get(season, {}))
        ratings.move_to(day)
        today = list(zip(today.index, today["home"], today["away"], today["at_home"], today["margin"]))
        rows += [(i, *ratings.compare(home, away)) for i, home, away, _, _ in today]
        for _, home, away, at_home, margin in today:
            ratings.update(home, away, at_home, margin)
    table = pd.DataFrame(rows, columns=["game", "gap", "variance"]).set_index("game")
    return table.loc[games.index], ratings


def walk_forward(games, rated, seasons, noise):
    """Each model's probability for the home team, fitted on the 10 seasons before."""
    parts, weights = [], {}
    x = model.features(games["at_home"], rated["gap"], rated["variance"], noise)
    for season in seasons:
        past = games["season"].between(season - FIT_SEASONS, season - 1).to_numpy()
        now = (games["season"] == season).to_numpy()
        part = games[now].join(rated[now])
        rate_at_home = games.loc[past & (games["at_home"] == 1), "home_win"].mean()
        part["cbb-home-rate"] = np.where(part["at_home"] == 1, rate_at_home, 0.5)
        weights[season] = fit_logistic(x[past], games.loc[past, "home_win"])
        part["cbb-team-ratings"] = model.probability(
            weights[season], part["at_home"], part["gap"], part["variance"], noise
        )
        parts.append(part)
    return pd.concat(parts), weights


def by_how_well_known(results, weights, noise, groups=5):
    """Compare expected and actual misses, from the best-known matchups to the least known."""
    home = results["season"].map(lambda s: weights[s][0] / weights[s][1])
    miss = results["margin"] - home * results["at_home"] - results["gap"]
    p, y = results["cbb-team-ratings"], results["home_win"]
    table = pd.DataFrame({
        "error": np.sqrt(results["variance"]), "expected": noise + results["variance"], "actual": miss**2,
        "p": np.maximum(p, 1 - p), "won": np.where(p > 0.5, y, 1 - y),
        "same": results["home_conference"] == results["away_conference"],
    })
    rows = []
    for _, part in table.groupby(pd.qcut(results["variance"], groups)):
        rows.append({
            "games": len(part),
            "same_conference": round(float(part["same"].mean()), 3),
            "rating_error_points": round(float(part["error"].mean()), 2),
            "expected_miss_points": round(float(np.sqrt(part["expected"].mean())), 2),
            "actual_miss_points": round(float(np.sqrt(part["actual"].mean())), 2),
            "favorite_predicted": round(float(part["p"].mean()), 4),
            "favorite_won": round(float(part["won"].mean()), 4),
        })
    return rows


def coverage(games, conferences, returning, weights, settings, seasons, start):
    """How often teams' win totals land inside 80% ranges set on one day of the season.

    Ratings stop learning on that day. `start` is days after the season opens.
    `luck_only` treats the probabilities as exact.
    """
    ratings, rows = Ratings(settings), []
    for season, played in games.groupby("season"):
        ratings.start_season(season, conferences[season], returning.get(season, {}))
        first, set_yet = played["day"].min() + start, False
        for day, today in played.groupby("day"):
            if day >= first and not set_yet and season in seasons:
                later = played[(played["day"] >= day) & ~played["postseason"]]
                rows += _win_totals(ratings, later, weights[season], settings.noise)
                set_yet = True
            ratings.move_to(day)
            for game in zip(today["home"], today["away"], today["at_home"], today["margin"]):
                ratings.update(*game)
    luck_only, inside = np.array(rows).T
    return {
        "days_into_season": start,
        "win_totals": len(rows),
        "inside_80_luck_only": round(float(luck_only.mean()), 4),
        "inside_80_with_uncertainty": round(float(inside.mean()), 4),
    }


def _win_totals(ratings, games, weights, noise):
    home = games["home"].map(ratings.index).to_numpy()
    away = games["away"].map(ratings.index).to_numpy()
    spread = ratings.spread
    variance = spread[home, home] + spread[away, away] - 2 * spread[home, away]
    gap = ratings.rating[home] - ratings.rating[away]
    p = model.probability(weights, games["at_home"].to_numpy(), gap, variance, noise)
    luck, miss = p * (1 - p), games["home_win"].to_numpy() - p
    push = luck * model.slope(weights, noise)  # wins gained per point of rating error
    rows = []
    for team in range(len(ratings.rating)):
        sign = (home == team).astype(int) - (away == team)
        if not sign.any():
            continue
        # How this team's win total moves with an error in each team's rating.
        pull = np.bincount(home, sign * push, len(ratings.rating))
        pull -= np.bincount(away, sign * push, len(ratings.rating))
        total, chance = (sign * miss).sum(), luck[sign != 0].sum()
        reach = Z80 * np.sqrt([chance, chance + pull @ spread @ pull])
        rows.append(abs(total) <= reach)
    return rows
