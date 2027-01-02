"""Walk-forward testing for tennis: rate, predict, then learn from each day."""

import numpy as np
import pandas as pd

from nocap.stats import expit, fit_logistic
from nocap.tennis.predictor import steepness
from nocap.tennis.ratings import SURFACES, Ratings


def rate(matches, settings):
    """The gap between the players before each match, in points for player a, and its variance. Uses results from before that day only."""
    ratings, rows = Ratings(settings), []
    result = matches["share"] + settings.win * (2 * matches["home_win"] - 1)
    every = list(zip(matches["day"], matches["a"], matches["b"], matches["surface"], result, matches["five"]))
    start = 0
    while start < len(every):
        day, end = every[start][0], start
        while end < len(every) and every[end][0] == day:
            _, a, b, surface, _, _ = every[end]
            rows.append(ratings.compare(a, b, day, surface))
            end += 1
        for _, a, b, surface, points, five in every[start:end]:
            ratings.update(a, b, day, surface, points, five)
        start = end
    return pd.DataFrame(rows, columns=["gap", "variance"], index=matches.index), ratings


def features(gap, variance, five, noise):
    """The gap in units of a typical miss, and again for best-of-five matches, where the better player wins more often.

    There is no constant, so swapping the players swaps the answer.
    """
    scaled = np.asarray(gap) / np.sqrt(noise + np.asarray(variance))
    return np.column_stack([scaled, scaled * np.asarray(five)])


def fit(x, won):
    """Weights, leaving out a column that is all zero: the women play no best-of-five matches."""
    used, weights = np.abs(x).sum(axis=0) > 0, np.zeros(x.shape[1])
    weights[used] = fit_logistic(x[:, used], won)
    return weights


def walk_forward(matches, x, seasons, window):
    """Player a's probability, with weights fitted on main-draw matches of the `window` seasons before. Returns the weights too."""
    p, weights = pd.Series(np.nan, matches.index), {}
    for season in seasons:
        past = (matches["season"].between(season - window, season - 1) & matches["main"] & (matches["season"] > matches["season"].min())).to_numpy()
        now = (matches["season"] == season).to_numpy()
        weights[season] = fit(x[past], matches["home_win"][past])
        p[now] = expit(x[now] @ weights[season])
    return p, weights


AHEAD = 28  # days of later matches to compare with


def pairs(matches, settings, weights, seasons, ahead=AHEAD, later_seasons=None):
    """Every match of `seasons` beside each later one that shares a player: what we need to measure how wrong the ratings are.

    If we have a player wrong, their later matches miss in the same direction. So each
    miss is multiplied by the misses of both players' matches over the next weeks, all
    predicted from what we knew before the first. Luck averages out to zero. Both matches
    must be in `seasons`, so later results cannot reach an estimate for earlier ones.
    `later_seasons` allows more for the second match, to see what that rule changes.

    Returns one row for each match, and one for each pair: the product of the two misses
    (top) and the square of what the ratings claim for it (bottom), both times the claim,
    on margins and on who won. A rematch is one pair, with both players' shares added.
    `player` is the one they share, or None in a rematch.
    """
    seasons, later_seasons = set(seasons), set(later_seasons or seasons)
    ratings, firsts, found = Ratings(settings), [], []
    result = matches["share"] + settings.win * (2 * matches["home_win"] - 1)
    every = list(zip(matches["day"], matches["a"], matches["b"], matches["surface"], result, matches["five"], matches["season"], matches["home_win"]))
    plays = {}
    for i, match in enumerate(every):
        for player in match[1:3]:
            plays.setdefault(player, []).append(i)
    place = {player: 0 for player in plays}

    def miss(match, day):
        _, a, b, surface, points, five, season, won = match
        gap, variance = ratings.compare(a, b, day, surface)
        variance += 2 * settings.drift * (match[0] - day)
        w = weights[season][0] + weights[season][1] * five
        p = expit(w * gap / np.sqrt(settings.noise + variance))
        return points - gap, won - p, p * (1 - p) * steepness(five, settings, variance), gap, variance

    start = 0
    while start < len(every):
        day, end = every[start][0], start
        while end < len(every) and every[end][0] == day:
            end += 1
        for i in range(start, end):
            _, a, b, surface, _, _, season, _ = every[i]
            if season not in seasons:
                continue
            points, wins, push, gap, variance = miss(every[i], day)
            claims, shared, following = {}, {}, set()
            for player in (a, b):
                _, spread = ratings.at(player, day)
                pull = [row[0] + (row[k] if (k := _place(surface)) else 0) for row in spread]
                while plays[player][place[player]] < i:
                    place[player] += 1
                is_next = True
                for j in plays[player][place[player] + 1:]:
                    later = every[j]
                    if later[0] > day + ahead:
                        break
                    if later[0] <= day or later[6] not in later_seasons:
                        continue
                    k = _place(later[3])
                    sign = 1 if (a == player) == (later[1] == player) else -1
                    shared[j] = None if j in claims else player
                    claims[j] = claims.get(j, 0) + sign * (pull[0] + (pull[k] if k else 0))
                    if is_next:
                        following.add(j)
                    is_next = False
            for j, claimed in claims.items():
                later_points, later_wins, later_push, _, _ = miss(every[j], day)
                in_wins = claimed * push * later_push
                found.append((i, j, season, every[j][6], every[j][0] - day, j in following,
                              points * later_points * claimed, claimed**2, wins * later_wins * in_wins, in_wins**2, shared[j]))
            firsts.append((i, season, gap, variance, points**2))
        for _, a, b, surface, points, five, *_ in every[start:end]:
            ratings.update(a, b, day, surface, points, five)
        start = end
    return (
        pd.DataFrame(firsts, columns=["match", "season", "gap", "variance", "miss2"]).set_index("match"),
        pd.DataFrame(found, columns=["match", "later", "season", "later_season", "days", "next", "top", "bottom", "win_top", "win_bottom", "player"]),
    )


def _place(surface):
    return SURFACES.index(surface) + 1 if surface in SURFACES else 0
