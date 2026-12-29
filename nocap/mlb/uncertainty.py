"""How far a probability could be from a team's true chance.

One game cannot show how wrong a probability was. Many games can: when a team
keeps doing better or worse than predicted, those misses share a cause, and the
size of the shared part measures the error in our view of that team. The same
goes for starting pitchers. Daily updates would hide those shared misses, so they
are measured with ratings held still from the start of each month. docs/uncertainty.md explains the method and its limits.

All variances here are on the log-odds scale, where errors add up.
"""

from collections import defaultdict

import numpy as np

from nocap.stats import Z80


def win_misses(results, column):
    """How far each result was from its probability, on the log-odds scale."""
    p = results[column].to_numpy()
    return (results["home_win"].to_numpy() - p) / (p * (1 - p))


def is_late(month):
    """From August on, after most trades, ratings are more wrong about teams."""
    return month >= 8


def period(date):
    """The month, with the few games of March in April and those of October in September."""
    return min(max(date // 100 % 100, 4), 9)


def _by_team(results, miss, luck):
    """For each team and month: whether it is late, who was involved, how far off we were, and luck."""
    months = results["date"].map(period)
    groups = defaultdict(list)
    for side, other, sign in (("home", "away", 1), ("away", "home", -1)):
        for season, month, team, *game in zip(
            results["season"], months, results[side], results[other], results[f"{side}_starter"],
            results[f"{other}_starter"], sign * miss, luck,
        ):
            groups[season, month, team].append(game)
    for (season, month, _), games in groups.items():
        yield season, is_late(month), *(np.array(x) for x in zip(*games))


def shared_misses(results, miss):
    """Products of misses for pairs of a team's games in one month, summed by season and period.

    Pairs against the same opponent are left out, because they share its error too.
    """
    sums = defaultdict(lambda: np.zeros(2))
    for season, after, opponents, own, _, m, _ in _by_team(results, miss, miss):
        product = np.outer(m, m)
        pair = opponents[:, None] != opponents
        same_starter = own[:, None] == own
        for kind, chosen in (("team", pair & ~same_starter), ("starter", pair & same_starter)):
            sums[season, after, kind] += product[chosen].sum(), chosen.sum()
    return sums


def _average(sums, seasons, kind, periods=(False, True)):
    total, pairs = sum(sums[s, after, kind] for s in seasons for after in periods)
    return total / pairs


def variances(wins, runs, seasons):
    """Our typical error over `seasons`, for one team in each period and for one starter.

    `wins` sets the overall size. `runs` sets how it differs by period, because
    runs show a team's level with much less luck than wins do.
    """
    team = max(_average(wins, seasons, "team"), 0.0)
    before, after = (
        team * max(_average(runs, seasons, "team", [p]), 0.0) / _average(runs, seasons, "team")
        for p in (False, True)
    )
    # Two starts by one pitcher share his team's error as well as his own.
    starter = max(_average(wins, seasons, "starter") - team, 0.0)
    return {"team_through_july": before, "team_from_august": after, "starter": starter}


def coverage(results, column, found):
    """How often teams' win totals for a month land inside 80% ranges.

    `found` holds the variances for each season, measured on earlier seasons only.
    `luck_only` shows what happens if the probabilities are treated as exact.
    """
    p = results[column].to_numpy()
    games = _by_team(results, results["home_win"].to_numpy() - p, p * (1 - p))
    rows = []
    for season, after, opponents, own, theirs, miss, luck in games:
        def shared(names, luck=luck):
            return sum(luck[names == name].sum() ** 2 for name in set(names))

        spread = found[season]
        team = spread["team_from_august" if after else "team_through_july"]
        error = team * (luck.sum() ** 2 + shared(opponents))
        error += spread["starter"] * (shared(own) + shared(theirs))
        reach = Z80 * np.sqrt([luck.sum(), luck.sum() + error])
        rows.append((after, *(abs(miss.sum()) <= reach)))
    after, luck_only, inside = np.array(rows).T
    return {
        "win_totals": len(rows),
        "inside_80_luck_only": round(float(luck_only.mean()), 4),
        "inside_80_with_uncertainty": round(float(inside.mean()), 4),
        "through_july": round(float(inside[~after].mean()), 4),
        "from_august": round(float(inside[after].mean()), 4),
    }
