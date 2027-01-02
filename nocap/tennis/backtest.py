"""Walk-forward testing for tennis: rate, predict, then learn from each day."""

import numpy as np
import pandas as pd

from nocap.stats import expit, fit_logistic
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


def shared_error(matches, settings, weights, seasons):
    """For each match: what scripts/ranges.py needs to measure how wrong the ratings are about players.

    If we have a player wrong, their later matches miss in the same direction. So each
    miss is multiplied by the misses of both players' matches over the next weeks, all
    predicted from what we knew before the first. Luck averages out to zero.
    """
    ratings, rows = Ratings(settings), []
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
        return points - gap, won - p, p * (1 - p) * w / np.sqrt(settings.noise + variance), variance

    start = 0
    while start < len(every):
        day, end = every[start][0], start
        while end < len(every) and every[end][0] == day:
            end += 1
        for i in range(start, end if every[start][6] in seasons else start):
            points, wins, push, variance = miss(every[i], day)
            sums = np.zeros(4)
            for player in every[i][1:3]:
                _, spread = ratings.at(player, day)
                pull = [row[0] + (row[k] if (k := _place(every[i][3])) else 0) for row in spread]
                while plays[player][place[player]] < i:
                    place[player] += 1
                for j in plays[player][place[player] + 1:]:
                    later = every[j]
                    if later[0] <= day:
                        continue
                    if later[0] > day + AHEAD or later[6] not in weights:
                        break
                    k = _place(later[3])
                    claimed = (pull[0] + (pull[k] if k else 0)) * (1 if (every[i][1] == player) == (later[1] == player) else -1)
                    later_points, later_wins, later_push, _ = miss(later, day)
                    in_wins = claimed * push * later_push
                    sums += points * later_points * claimed, claimed**2, wins * later_wins * in_wins, in_wins**2
            rows.append((every[i][6], variance, points**2, *sums))
        for _, a, b, surface, points, five, *_ in every[start:end]:
            ratings.update(a, b, day, surface, points, five)
        start = end
    return pd.DataFrame(rows, columns=["season", "variance", "miss2", "top", "bottom", "win_top", "win_bottom"])


def _place(surface):
    return SURFACES.index(surface) + 1 if surface in SURFACES else 0
