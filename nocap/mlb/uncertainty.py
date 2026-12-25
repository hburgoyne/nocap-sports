"""How far a probability could be from a team's true chance.

One game cannot show how wrong a probability was. Many games can: when a team
keeps doing better or worse than predicted, those misses share a cause, and the
size of the shared part measures the error in our view of that team. The same
goes for starting pitchers. docs/uncertainty.md explains the method and its limits.

All variances here are on the log-odds scale, where errors add up.
"""

from collections import defaultdict

import numpy as np

from nocap.mlb.models import expit, logit

Z80 = 1.2816  # standard deviations on each side of an 80% range


def range80(p, variance):
    reach = Z80 * np.sqrt(variance)
    return expit(logit(p) - reach), expit(logit(p) + reach)


def _by_team(results, column):
    """For each team and half-season: who was involved, how far off we were, and luck.

    Half-seasons are through May and from June on.
    """
    p = results[column].to_numpy()
    miss, luck = results["home_win"].to_numpy() - p, p * (1 - p)
    half = results["season"] * 10 + (results["date"] // 100 % 100 >= 6)
    groups = defaultdict(list)
    for side, other, sign in (("home", "away", 1), ("away", "home", -1)):
        for key, team, *game in zip(
            half, results[side], results[other], results[f"{side}_starter"],
            results[f"{other}_starter"], sign * miss, luck,
        ):
            groups[key, team].append(game)
    for (key, _), games in groups.items():
        yield key // 10, *(np.array(x) for x in zip(*games))


def shared_misses(results, column):
    """Products of misses for pairs of a team's games, summed by season.

    Pairs against the same opponent are left out, because they share its error too.
    """
    sums = defaultdict(lambda: np.zeros(2))
    for season, opponents, own, _, miss, luck in _by_team(results, column):
        product = np.outer(miss / luck, miss / luck)
        pair = opponents[:, None] != opponents
        same_starter = own[:, None] == own
        for kind, chosen in (("team", pair & ~same_starter), ("starter", pair & same_starter)):
            sums[season, kind] += product[chosen].sum(), chosen.sum()
    return sums


def variances(sums, seasons):
    """Average shared error over `seasons`, for one team and for one starter."""
    team, both = (sum(sums[s, kind] for s in seasons) for kind in ("team", "starter"))
    team = max(team[0] / team[1], 0.0)
    # Two starts by one pitcher share his team's error as well as his own.
    return {"team": team, "starter": max(both[0] / both[1] - team, 0.0)}


def coverage(results, column, found):
    """How often teams' half-season win totals land inside 80% ranges.

    `found` holds the variances for each season, measured on earlier seasons only.
    `luck_only` shows what happens if the probabilities are treated as exact.
    """
    inside = {"luck_only": [], "with_uncertainty": []}
    for season, opponents, own, theirs, miss, luck in _by_team(results, column):
        def shared(names):
            return sum(luck[names == name].sum() ** 2 for name in set(names))

        error = found[season]["team"] * (luck.sum() ** 2 + shared(opponents))
        error += found[season]["starter"] * (shared(own) + shared(theirs))
        for name, variance in (("luck_only", luck.sum()), ("with_uncertainty", luck.sum() + error)):
            inside[name].append(abs(miss.sum()) <= Z80 * np.sqrt(variance))
    return {
        "win_totals": len(inside["luck_only"]),
        **{f"inside_80_{name}": round(float(np.mean(v)), 4) for name, v in inside.items()},
    }
