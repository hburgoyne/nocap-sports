"""Walk-forward testing for team ratings: rate, predict, then learn from each day."""

import numpy as np
import pandas as pd

from nocap.engine import model
from nocap.engine.ratings import Ratings, Settings
from nocap.stats import Z80, fit_logistic


def rate(games, conferences, rosters, settings=Settings()):
    """Expected margin and its variance for every game, from results before that day.

    The margin includes the home team's own edge and any tired legs, but not the
    usual home advantage. News about players counts towards the margin, and is
    taken out again before the ratings learn from the result. A `learn` column,
    where a league has one, is what they learn from instead of the margin.
    """
    ratings, rows, news = Ratings(settings), [], player_news(games, settings)
    learn = games.get("learn", games["margin"])
    for (season, day), today in games.groupby(["season", "day"], sort=True):
        ratings.start_season(season, conferences[season], rosters.get(season, {}))
        ratings.move_to(day)
        today = list(zip(today.index, today["home"], today["away"], today["at_home"], learn[today.index]))
        for i, home, away, at_home, _ in today:
            gap, variance = ratings.compare(home, away)
            rows.append((i, gap + ratings.edge(home, away, at_home) + news[i], variance))
        for i, home, away, at_home, margin in today:
            ratings.update(home, away, at_home, margin - news[i])
    table = pd.DataFrame(rows, columns=["game", "gap", "variance"]).set_index("game")
    return table.loc[games.index], ratings


def player_news(games, settings):
    """Points for the home team from news about players, where a league has any."""
    if not settings.news:
        return pd.Series(0.0, games.index)
    return settings.news * (games["home_news"] - games["away_news"])


def home_rate(games, season, window):
    """The baseline: how often home teams won over the `window` seasons before."""
    past = games["season"].between(season - window, season - 1) & (games["at_home"] == 1)
    return games.loc[past, "home_win"].mean()


def baseline(games, window):
    rates = {s: home_rate(games, s, window) for s in games["season"].unique()}
    return games["season"].map(rates).where(games["at_home"] == 1, 0.5)


def walk_forward(games, rated, seasons, noise, window):
    """The home team's probability, `p`, with weights fitted on the `window` seasons before."""
    parts, weights = [], {}
    x = model.features(games["at_home"], rated["gap"], rated["variance"], noise)
    for season in seasons:
        past = games["season"].between(season - window, season - 1).to_numpy()
        now = (games["season"] == season).to_numpy()
        part = games[now].join(rated[now])
        weights[season] = fit_logistic(x[past], games.loc[past, "home_win"])
        part["p"] = model.probability(
            weights[season], part["at_home"], part["gap"], part["variance"], noise
        )
        parts.append(part)
    return pd.concat(parts), weights


def by_how_well_known(results, weights, noise, groups=5):
    """Compare expected and actual misses, from the best-known matchups to the least known."""
    home = results["season"].map(lambda s: weights[s][0] / weights[s][1])
    miss = results.get("learn", results["margin"]) - home * results["at_home"] - results["gap"]
    p, y = results["p"], results["home_win"]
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


def coverage(games, conferences, rosters, weights, settings, seasons, start):
    """How often teams' win totals land inside 80% ranges set on one day of the season.

    Ratings stop learning on that day, and later games count as less certain, as
    in the published ranges. `start` is days after the season opens. `luck_only`
    treats the probabilities as exact.
    """
    ratings, rows, news = Ratings(settings), [], player_news(games, settings)
    learn = games.get("learn", games["margin"])
    for season, played in games.groupby("season"):
        ratings.start_season(season, conferences[season], rosters.get(season, {}))
        first, set_yet = played["day"].min() + start, False
        for day, today in played.groupby("day"):
            ratings.move_to(day)
            if day >= first and not set_yet and season in seasons:
                later = played[(played["day"] >= day) & ~played["postseason"]]
                if settings.news:
                    later = later.assign(**_news_that_day(later))
                rows += _win_totals(ratings, later, weights[season], settings)
                set_yet = True
            for game in zip(today["home"], today["away"], today["at_home"], learn[today.index] - news[today.index]):
                ratings.update(*game)
    luck_only, inside = np.array(rows).T
    return {
        "days_into_season": start,
        "win_totals": len(rows),
        "inside_80_luck_only": round(float(luck_only.mean()), 4),
        "inside_80_with_uncertainty": round(float(inside.mean()), 4),
    }


def _news_that_day(later):
    """Each team's news before its next game, held for the rest of the season."""
    known = pd.concat([later.set_index(side)[["day", f"{side}_news"]].set_axis(["day", "news"], axis=1) for side in ("home", "away")])
    known = known.sort_values("day", kind="stable").groupby(level=0)["news"].first()
    return {f"{side}_news": later[side].map(known) for side in ("home", "away")}


def _win_totals(ratings, games, weights, settings):
    noise, days = settings.noise, games["day"].to_numpy() - ratings.day
    home = games["home"].map(ratings.index).to_numpy()
    away = games["away"].map(ratings.index).to_numpy()
    spread = ratings.spread
    variance = spread[home, home] + spread[away, away] - 2 * spread[home, away]
    gap = ratings.rating[home] - ratings.rating[away]
    gap = gap + games["at_home"].to_numpy() * games["home"].map(ratings.home_edge).to_numpy()
    gap = gap + player_news(games, settings).to_numpy()
    p = model.probability(weights, games["at_home"].to_numpy(), gap, variance, noise)
    luck, miss = p * (1 - p), games["home_win"].to_numpy() - p
    # Wins gained per point of rating error. A chance that already allows for the error moves less.
    push = luck * model.slope(weights, noise + variance + 2 * settings.drift * days)
    rows = []
    for team in range(len(ratings.rating)):
        sign = (home == team).astype(int) - (away == team)
        if not sign.any():
            continue
        mine = sign != 0
        # How this team's win total moves with an error in each team's rating.
        pull = np.bincount(home, sign * push, len(ratings.rating))
        pull -= np.bincount(away, sign * push, len(ratings.rating))
        total, chance = (sign * miss).sum(), luck[mine].sum()
        # `chance` covers everything that can happen in one game, our error included. So
        # the error adds only what games share, and each game's own part is taken out.
        later, when = push[mine], days[mine]
        shared = pull @ spread @ pull - later**2 @ variance[mine]
        # Teams keep changing after today. The team's own changes carry from game to game.
        shared += settings.drift * (later @ np.minimum.outer(when, when) @ later - later**2 @ when)
        reach = Z80 * np.sqrt([chance, chance + max(shared, 0)])
        rows.append(abs(total) <= reach)
    return rows
