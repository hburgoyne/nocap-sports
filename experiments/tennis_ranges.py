"""Check the tennis ranges on invented tours, where we know every true chance of winning.

    python experiments/tennis_ranges.py        # both tours' settings. Needs no data

Real matches never show a true chance, so they can only test the average size of our
error (scripts/ranges.py). Here each player has a true level, tournaments are knockouts
where winners play on, and the live code rates the players and builds each range. We then
count how often the range holds the true chance, and on which side it misses.

"As claimed" follows the ratings' own assumptions. The others break them, one at a time.
"""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from statistics import NormalDist

import numpy as np
import pandas as pd

from nocap.tennis import backtest, models
from nocap.tennis.predictor import chance
from nocap.tennis.ratings import SURFACES

SEASONS, TESTED = range(1, 11), range(7, 11)
WORLDS = {
    "as claimed": {},
    "50% more real variance": {"more": 1.5},
    "long breaks": {"breaks": True},
    "sudden changes": {"shocks": True},
    "rare clay and grass": {"rare": True},
    "heavy tails": {"luck": "heavy"},
    "normal luck": {"luck": "normal"},
    "players closer together": {"room": 1},
    "players further apart": {"room": 9},
}


def true_settings(tour):
    """The sizes that the ranges claim. For the women, WIDER says that every variance, luck included, is really larger than in SETTINGS."""
    s, w = models.SETTINGS[tour], models.WIDER[tour]
    return replace(s, noise=s.noise * w, newcomer=s.newcomer * w, drift=s.drift * w, surface=s.surface * w, surface_drift=s.surface_drift * w, win=0)


def invent(settings, seed, more=1.0, breaks=False, shocks=False, rare=False, luck="logistic", room=3):
    """Ten seasons of a tour: 300 players, two or three knockouts a week, and four Grand Slams."""
    rng = np.random.default_rng(seed)
    draw, below = {  # a draw with a variance of 1, and the chance that it is below a number
        "logistic": (lambda size: rng.logistic(size=size) * 3**0.5 / np.pi, lambda z: 1 / (1 + np.exp(-z * np.pi / 3**0.5))),
        "normal": (rng.standard_normal, np.vectorize(NormalDist().cdf)),
        "heavy": (lambda size: rng.standard_t(3, size) / 3**0.5, lambda z: 0.5 + (z / (1 + z**2) + np.arctan(z)) / np.pi),
    }[luck]
    sizes = np.sqrt(more * np.array([settings.newcomer, *[settings.surface] * 3]))
    changes = np.sqrt(more * 7 * np.array([settings.drift, *[settings.surface_drift] * 3]))
    middle = settings.start * np.array([1, 0, 0, 0])
    keep = np.sqrt(1 - changes**2 / (sizes**2 * np.array([room, 1, 1, 1])))  # levels must not wander off

    def newcomers(n):
        return middle + rng.standard_normal((n, 4)) * sizes

    level, names, count, rows, back, event = newcomers(300), list(range(300)), 300, [], np.zeros(300), 0
    for week in range(52 * len(SEASONS)):
        season, of_year = week // 52 + 1, week % 52
        level = middle + keep * (level - middle) + draw((300, 4)) * changes
        if shocks:  # about one player in a hundred each week: an injury, or a leap in form
            level[:, 0] += (rng.random(300) < 0.01) * rng.normal(0, 12, 300)
        for i in np.flatnonzero(rng.random(300) < 0.1 / 52):  # one in ten leaves each year
            level[i], names[i], count, back[i] = newcomers(1)[0], count, count + 1, 0
        if breaks:  # one in five each year, for three to nine months, and not the same afterwards
            for i in np.flatnonzero((rng.random(300) < 0.2 / 52) & (back <= week)):
                back[i], level[i, 0] = week + rng.integers(13, 39), level[i, 0] + rng.normal(-4, 8)
        if of_year >= 46:
            continue
        slam = of_year in (2, 20, 26, 34)
        surface = (of_year in (19, 20, 21)) + 2 * (of_year in (25, 26)) if rare else (14 <= of_year < 23) + 2 * (23 <= of_year < 28)
        free = np.flatnonzero(back <= week)
        appeal = level[free, 0] / 10 + rng.gumbel(size=len(free))  # better players enter more often
        entered = free[np.argsort(-appeal)]
        for size in [128] if slam else [64, 32, 32]:
            field, entered, event = rng.permutation(entered[:size]), entered[size:], event + 1
            day = 7 * week
            while len(field) > 1:
                a, b = field[::2], field[1::2]
                gap = level[a, 0] + level[a, surface + 1] - level[b, 0] - level[b, surface + 1]
                spread = (settings.noise * (settings.five if slam else 1)) ** 0.5
                result = gap + spread * draw(len(a))
                for x, y, points, sure, real in zip(a, b, result, below(gap / spread), gap):
                    rows.append((day, str(names[x]), str(names[y]), SURFACES[surface], points, int(points > 0), slam and settings.five < 1, season, True, event, sure, real))
                field, day = np.where(result > 0, a, b), day + 1
    return pd.DataFrame(rows, columns=["day", "a", "b", "surface", "share", "home_win", "five", "season", "main", "event_id", "truth", "real_gap"])


def ranges(tour, world, seed=0):
    """Each tested match with its true chance and the range that the live code gives, and the shared error that ranges.py would find."""
    settings = replace(models.SETTINGS[tour], win=0)  # the invented result already holds everything a result says
    matches = invent(true_settings(tour), seed, **WORLDS[world])
    rated, _ = backtest.rate(matches, settings)
    x = backtest.features(rated["gap"], rated["variance"], matches["five"], settings.noise)
    _, weights = backtest.walk_forward(matches, x, TESTED, models.FIT_SEASONS)
    table = matches.join(rated).join(history(matches))[matches["season"].isin(TESTED)]
    weight = {name: table["season"].map(lambda s, i=i: weights[s][i]) for i, name in enumerate(("gap", "five"))}
    table["p"], (table["low"], table["high"]) = chance(table["gap"], table["variance"], table["five"], settings, weight)
    _, pairs = backtest.pairs(matches, settings, weights, TESTED)
    return table, pairs


def measure(table):
    """How often ranges hold the true chance, how often it is below or above for the favorite, and how wide they are."""
    favorite = table["p"] >= 0.5
    below, above = table["truth"] < table["low"], table["truth"] > table["high"]
    return {"matches": len(table), "inside": 1 - (below | above).mean(), "worse": below.where(favorite, above).mean(),
            "better": above.where(favorite, below).mean(), "width": 100 * (table["high"] - table["low"]).median()}


def history(matches):
    """For each match: how many the less experienced player had played, and the longer of the two players' breaks."""
    played, last, rows = {}, {}, []
    for day, a, b in zip(matches["day"], matches["a"], matches["b"]):
        rows.append((min(played.get(p, 0) for p in (a, b)), max(day - last.get(p, day) for p in (a, b))))
        for p in (a, b):
            played[p], last[p] = played.get(p, 0) + 1, day
    return pd.DataFrame(rows, columns=["fewest", "away"], index=matches.index)


def run(job):
    tour, world, seed = job
    table, pairs = ranges(tour, world, seed)
    event = table["event_id"]
    return table, pairs.assign(top=pairs["top"] / models.WIDER[tour], same=pairs["match"].map(event) == pairs["later"].map(event))


def error(pairs):
    return " / ".join(f"{pairs[f'{kind}top'].sum() / pairs[f'{kind}bottom'].sum():.2f}" for kind in ("", "win_"))


def row(m):
    return f"{m['inside']:.0%} | {m['worse']:.0%} | {m['better']:.0%} | {m['width']:.0f} |"


def main():
    found = {}
    with ProcessPoolExecutor() as pool:
        jobs = [(tour, world, seed) for tour in models.TOURS for world in WORLDS for seed in range(3)]
        for (tour, world, _), parts in zip(jobs, pool.map(run, jobs)):
            found.setdefault((tour, world), []).append(parts)
    print("| Tour | Invented world | Range holds the true chance | Favorite truly worse | Truly better | Points wide | Shared error, another tournament | Same tournament |")
    print("|---|---|---|---|---|---|---|---|")
    for (tour, world), parts in found.items():
        pairs = pd.concat([part for _, part in parts])
        print(f"| {tour.upper()} | {world} | {row(measure(pd.concat([t for t, _ in parts])))} {error(pairs[~pairs['same']])} | {error(pairs[pairs['same']])} |")
    print("\n| Tour | Matches, as claimed | Range holds the true chance | Favorite truly worse | Truly better | Points wide |\n|---|---|---|---|---|---|")
    for tour in models.TOURS:
        table = pd.concat([t for t, _ in found[tour, "as claimed"]], ignore_index=True)
        third, sure = pd.qcut(table["variance"], 3, labels=False), (table["p"] - 0.5).abs()
        for name, part in {
            "best of five": table[table["five"]], "best of three": table[~table["five"]],
            "a player with under 10 matches": table[table["fewest"] < 10], "a break of over 60 days": table[table["away"] > 60],
            "grass": table[table["surface"] == "grass"], "surest third": table[third == 0], "least sure third": table[third == 2],
            "favorite at 50% to 60%": table[sure < 0.1], "favorite above 80%": table[sure > 0.3],
        }.items():
            if len(part):
                print(f"| {tour.upper()} | {name} | {row(measure(part))}")


if __name__ == "__main__":
    main()
