"""Measure how wrong a league's ratings really are about single games, to set how wide its ranges should be.

    python scripts/ranges.py nfl           # or atp, cbb, cfb, nba, nhl, wta. Practice seasons, then the later ones

One game cannot show how wrong we were, because most of any miss is luck. But if we
have a team wrong, its later games miss in the same direction. So each game's miss
is multiplied by the misses of both teams' games over the next weeks, all predicted
from what we knew before the first one. Luck averages out to zero. What is left is
our error about teams, which we compare with the error that the model claims.

`share` is the real error variance over the claimed one: 1 means that the ranges are
right, and 0.25 that they should be half as wide. tests/test_ranges.py checks the
method on an invented league, where the answer is known.

The last lines are an outside check. They ask the same about closing odds: how far
they are from ours, and how wrong they are about teams themselves. Prints totals only.
"""

import argparse
import math

import numpy as np
import pandas as pd
from league import parts

import odds

from nocap.catalog import TENNIS, primary
from nocap.engine import backtest, model
from nocap.engine.ratings import Ratings
from nocap.stats import expit, fit_logistic, logit

AHEAD = {"nfl": 28, "cfb": 28}  # days of later games to compare with. Football teams play once a week
DEFAULT_AHEAD = 14


def products(history, settings, seasons, ahead, weights, other=None):
    """For each game: the sums of (miss x later miss x claimed) and (claimed x claimed) over later games.

    Their ratio, over many games, is `share`. `claimed` is the covariance that the
    model gives the two errors, so pairs that say more about it count more. It is
    measured twice: on final margins (top, bottom), and on who won against the
    probability (win_top, win_bottom), which is noisier but is what the range is for.
    `other` holds someone else's probabilities. Their misses then replace ours in
    the first game of each pair, which measures their error instead.
    """
    games, conferences, rosters = history
    games = games[games["season"] <= max(seasons)]
    news = backtest.player_news(games, settings)
    played = games.get("learn", games["margin"]) - news
    ratings, rows = Ratings(settings), []
    for season, part in games.groupby("season", sort=True):
        ratings.start_season(season, conferences[season], rosters.get(season, {}))
        opened = part["day"].min()
        h, a = (part[side].map(ratings.index).to_numpy() for side in ("home", "away"))
        day, at_home, margin = part["day"].to_numpy(), part["at_home"].to_numpy(), played[part.index].to_numpy()
        won, known, tired = part["home_win"].to_numpy(), news[part.index].to_numpy(), legs(part) * settings.tired
        for today in np.unique(day).tolist():
            ratings.move_to(today)
            now, later = np.flatnonzero(day == today), np.flatnonzero((day > today) & (day <= today + ahead))
            if season in seasons and len(later):
                fitted, spread = weights[season], ratings.spread
                edge = np.array([ratings.home_edge(t) for t in ratings.index])

                def misses(i):
                    gap = ratings.rating[h[i]] - ratings.rating[a[i]] + at_home[i] * edge[h[i]] + tired[i]
                    variance = spread[h[i], h[i]] + spread[a[i], a[i]] - 2 * spread[h[i], a[i]] + 2 * settings.drift * (day[i] - today)
                    p = model.probability(fitted, at_home[i], gap + known[i], variance, settings.noise)
                    return margin[i] - gap - at_home[i] * fitted[0] / fitted[1], won[i] - p, p * (1 - p) * model.slope(fitted, settings.noise + variance), variance

                points, wins, push, variance = misses(now)
                later_points, later_wins, later_push, _ = misses(later)
                if other is not None:
                    wins = won[now] - other.reindex(part.index[now]).to_numpy()
                pull = spread[:, h[now]] - spread[:, a[now]]  # teams x games today
                claimed = pull[h[later]] - pull[a[later]]  # later games x games today
                in_wins = claimed * np.outer(later_push, push)
                rows.append(pd.DataFrame({
                    "game": part.index[now], "season": season, "days_in": today - opened, "variance": variance, "miss2": points**2,
                    "top": points * (later_points @ claimed), "bottom": (claimed**2).sum(axis=0),
                    # Weighted so that, as with margins, a lopsided game says less
                    "win_top": wins * (later_wins @ in_wins), "win_bottom": (in_wins**2).sum(axis=0),
                }))
            for i in now:
                ratings.update(part["home"].iat[i], part["away"].iat[i], at_home[i], margin[i])
    return pd.concat(rows).set_index("game").dropna()


def legs(games):
    """1 if only the away team played the night before, -1 if only the home team did."""
    days = set(zip(games["home"], games["day"])) | set(zip(games["away"], games["day"]))
    before = [[(team, day - 1) in days for team, day in zip(games[side], games["day"])] for side in ("home", "away")]
    return np.array(before[1], int) - np.array(before[0], int)


def share(rows, kind="", draws=2000):
    """The ratio, with a 95% interval from redrawing whole seasons."""
    by = rows.groupby("season")[[f"{kind}top", f"{kind}bottom"]].sum().to_numpy()
    picks = np.random.default_rng(0).integers(len(by), size=(draws, len(by)))
    tops, bottoms = by[picks].sum(axis=1).T
    low, high = np.quantile(tops / bottoms, [0.025, 0.975])
    return by[:, 0].sum() / by[:, 1].sum(), low, high


def line(name, part, kinds=(("margins", ""), ("wins", "win_"))):
    found = ",  ".join("{} {:.2f} ({:.2f} to {:.2f})".format(kind, *share(part, prefix)) for kind, prefix in kinds)
    print(f"{name:36} {len(part):6,} games  share by {found}  claimed error {part['variance'].mean()**0.5:.2f}, typical miss {part['miss2'].mean()**0.5:.2f}", flush=True)


def report(rows):
    line("All", rows)
    for column, groups in (
        ("variance", pd.qcut(rows["variance"], 3, labels=["Best known", "Middle", "Least known"])),
        ("days_in", pd.cut(rows["days_in"], [-1, 27, 69, 400], labels=["First 4 weeks", "Weeks 5 to 10", "Later"])),
    ):
        for name, part in rows.groupby(groups, observed=True):
            line(f"  {name}", part)


def postseason(table):
    """How much more we miss by after the regular season than the ratings' own error explains, in points squared.

    Those games have too few later ones for `share`, so this assumes that luck is the same in both.
    """
    table = table.assign(rest=table["miss2"] - table["variance"])
    by = table.groupby(["postseason", "season"])["rest"].agg(["sum", "count"]).unstack(fill_value=0)
    sums, counts = by["sum"].to_numpy(), by["count"].to_numpy()
    picks = np.random.default_rng(0).integers(sums.shape[1], size=(2000, sums.shape[1]))
    regular, post = sums[:, picks].sum(axis=2) / counts[:, picks].sum(axis=2)
    found, (low, high) = sums[1].sum() / counts[1].sum() - sums[0].sum() / counts[0].sum(), np.quantile(post - regular, [0.025, 0.975])
    print(f"  Postseason                         {counts[1].sum():6,} games  extra error squared {found:.2f} ({low:.2f} to {high:.2f})")


def sensitivity(history, settings, seasons, ahead, weights):
    """Whether the answer depends on how far ahead we look, or on any one season. Later games stay within the season."""
    for days in (7, 14, 28, 56):
        line(f"  Later games within {days} days", products(history, settings, seasons, days, weights))
    rows = products(history, settings, seasons, ahead, weights)
    for name, kind in (("margins", ""), ("wins", "win_")):
        by = rows.groupby("season")[[f"{kind}top", f"{kind}bottom"]].sum()
        each = [(by[f"{kind}top"].drop(s).sum() / by[f"{kind}bottom"].drop(s).sum()) for s in by.index] if len(by) > 1 else [float("nan")]
        print(f"  Leaving out one season at a time, by {name}: {min(each):.2f} to {max(each):.2f}")


def curve(games, rated, seasons, noise, window):
    """Whether who wins follows the normal curve or the logistic one, which differ for clear favorites. Above 0, normal is better.

    Ranges assume the logistic one. experiments/league_ranges.py shows what that does to them if luck is normal.
    """
    x, rows = model.features(games["at_home"], rated["gap"], rated["variance"], noise), []
    for season in seasons:
        past, now = (games["season"].between(season - window, season - 1)).to_numpy(), (games["season"] == season).to_numpy()
        y = games["home_win"].to_numpy()
        p, q = expit(x[now] @ fit_logistic(x[past], y[past])), bell(x[now] @ fit_normal(x[past], y[past]))
        won = y[now] == 1
        rows.append(pd.DataFrame({"season": season, "p": np.maximum(p, 1 - p), "q": np.where(p > 0.5, q, 1 - q), "won": np.where(p > 0.5, won, ~won),
                                  "better": np.log(np.where(won, q, 1 - q)) - np.log(np.where(won, p, 1 - p))}))
    table = pd.concat(rows)
    by = table.groupby("season")["better"].agg(["sum", "count"]).to_numpy()
    sums, counts = by[np.random.default_rng(0).integers(len(by), size=(2000, len(by)))].sum(axis=1).T
    low, high = np.quantile(1000 * sums / counts, [0.025, 0.975])
    print(f"  Normal curve against logistic, log loss in thousandths: {1000 * table['better'].mean():+.2f} ({low:+.2f} to {high:+.2f})")
    for start, end in ((0.5, 0.8), (0.8, 0.9), (0.9, 0.95), (0.95, 1)):
        part = table[table["p"].between(start, end, inclusive="left")]
        if len(part) > 30:
            error = (part["won"].mean() * (1 - part["won"].mean()) / len(part)) ** 0.5
            print(f"    Favorite at {start:.0%} to {end:.0%}: {len(part):6,} games, won {part['won'].mean():.1%} (give or take {error:.1%}), logistic {part['p'].mean():.1%}, normal {part['q'].mean():.1%}")


bell = np.vectorize(lambda z: 0.5 * math.erfc(-z / 2**0.5))


def fit_normal(x, y):
    """Like fit_logistic, for the normal curve."""
    weights = fit_logistic(x, y) / 1.68
    for _ in range(8):  # Fisher scoring
        z = np.clip(x @ weights, -6, 6)
        p, rise = bell(z), np.exp(-(z**2) / 2) / (2 * np.pi) ** 0.5
        weights = weights + np.linalg.solve((x.T * rise**2 / (p * (1 - p))) @ x, x.T @ (rise * (y - p) / (p * (1 - p))))
    return weights


def main(league):
    if league in TENNIS:
        import tennis_ranges

        return tennis_ranges.main(league)
    data, about = parts(league)
    settings, ahead = about.SETTINGS[primary(league)], AHEAD.get(league, DEFAULT_AHEAD)
    history = games, _, _ = data.load(range(data.FIRST_SEASON, max(about.UNSEEN_SEASONS) + 1))
    rated, _ = backtest.rate(*history, settings)
    learn = games.get("learn", games["margin"])
    for name, seasons in (("Practice", about.PRACTICE_SEASONS), ("Later", about.UNSEEN_SEASONS)):
        print(f"{name} seasons, {min(seasons)}-{max(seasons)}")
        results, weights = backtest.walk_forward(games, rated, seasons, settings.noise, about.FIT_SEASONS)
        report(products(history, settings, seasons, ahead, weights))
        home = results["season"].map(lambda s: weights[s][0] / weights[s][1])
        miss = learn[results.index] - home * results["at_home"] - results["gap"]
        postseason(results.assign(miss2=miss**2))
        sensitivity(history, settings, seasons, ahead, weights)
        print(f"  Typical gap {results['gap'].std():.2f}, fitted weight {np.mean([weights[s][1] for s in seasons]):.2f}")
        curve(games, rated, seasons, settings.noise, about.FIT_SEASONS)

    table, _ = odds.by_ratings(league)
    table = table[table["closing"].between(0.001, 0.999)]
    seasons = sorted(table["season"].unique())
    history = games, _, _ = data.load(range(data.FIRST_SEASON, max(seasons) + 1))
    rated, _ = backtest.rate(*history, settings)
    table["key"] = table["index"] if "index" in table else table.index
    table = table.set_index("key")
    apart = (logit(table["closing"]) - logit(table["p"])) / table["slope"]  # in points
    print(f"Closing odds, {min(seasons)}-{max(seasons)}")
    for name, part in table.groupby(table["postseason"].map({False: "regular season", True: "postseason"})):
        inside = part["closing"].between(part["low"], part["high"]).mean()
        print(f"  {name:32} {len(part):6,} games  {inside:.1%} inside our range, squared distance from ours {(apart[part.index] ** 2).mean():.2f}, "
              f"claimed error squared {part['variance'].mean():.2f}")
    if len(seasons) > 1:
        _, weights = backtest.walk_forward(games, rated, seasons, settings.noise, about.FIT_SEASONS)
        wins = (("wins", "win_"),)
        line("  Error of our ratings, same games", products(history, settings, seasons, ahead, weights).reindex(table.index).dropna(), wins)
        line("  Error of closing odds", products(history, settings, seasons, ahead, weights, table["closing"]), wins)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("league", choices=["atp", "cbb", "cfb", "nba", "nfl", "nhl", "wta"])
    main(parser.parse_args().league)
