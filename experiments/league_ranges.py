"""Check the team sports' ranges on invented leagues, where we know every true chance of winning.

    python experiments/league_ranges.py            # all five leagues. Needs no data
    python experiments/league_ranges.py nfl nhl 5  # only these, with five invented histories for each world

Real games never show a true chance, so they can only test the average size of our
error (scripts/ranges.py). Here each team has a true strength, and the live code rates
the teams and builds each range from scores alone. We then count how often the range
holds the true chance, and on which side it misses. Baseball is in mlb_ranges.py.

"As claimed" follows the ratings' own assumptions. The others break them, one at a time.
The true chance counts everything that is settled before the game, known to us or not.
"""

import importlib
import math
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # one process for each core is faster than each using them all
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ranges as shared_error  # noqa: E402

from nocap.catalog import primary  # noqa: E402
from nocap.engine import backtest, model  # noqa: E402
from nocap.nhl.data import GOALS_PER_SHOT, SHOTS  # noqa: E402
from nocap.stats import Z80, expit, range80  # noqa: E402

LEAGUES = ("cbb", "cfb", "nba", "nfl", "nhl")
WINDOW = {"cbb": 5, "cfb": 10, "nba": 5, "nfl": 10, "nhl": 4}  # seasons the weights are fitted on. As published, but college basketball's 10 would only take longer
HISTORIES = {"cbb": 3}  # invented histories for each world. 12 in the other leagues, which have fewer games
TEST = 4  # the last seasons of each history, which we count
SHAPE = {  # teams, conferences, weeks or days of play, and for the daily leagues the games each day
    "cbb": dict(teams=360, conferences=32, weeks=17, outside=6), "cfb": dict(teams=130, conferences=10, weeks=13, outside=4),
    "nfl": dict(teams=32, conferences=1, weeks=18, outside=0), "nba": dict(teams=30, conferences=1, days=165, games=7),
    "nhl": dict(teams=32, conferences=1, days=175, games=7),
}
WORLDS = {
    "as claimed": {},
    "50% more real variance": {"more": 1.5},
    "half the real variance": {"more": 0.5},
    "sudden changes": {"shocks": True},
    "news we miss": {"unseen": True},
    "heavy tails": {"luck": "heavy"},
    "logistic luck": {"luck": "logistic"},
    "one home advantage for all": {"own_homes": False},
    "conferences rarely meet": {"apart": True},  # college only
    "no extra doubt in bowls": {"bowls": False},  # college football only
}
ONLY = {"conferences rarely meet": ("cbb", "cfb"), "no extra doubt in bowls": ("cfb",), "one home advantage for all": ("cbb", "nba"),
        "heavy tails": ("cbb", "cfb", "nba", "nfl"), "logistic luck": ("cbb", "cfb", "nba", "nfl")}  # NHL luck comes from goals
TRIED = ("as claimed", "50% more real variance", "heavy tails", "logistic luck")  # worlds where other ways to set the range are compared


def heavy(z):
    """The chance that Student's t with 5 degrees of freedom, scaled to a variance of 1, is below z."""
    angle = np.arctan(z / 3**0.5)
    return 0.5 + (angle + np.sin(angle) * np.cos(angle) * (1 + 2 / 3 * np.cos(angle) ** 2)) / np.pi


LUCK = {  # a draw with a variance of 1, and the chance that it is below a number
    "normal": (lambda rng, n: rng.standard_normal(n), model.bell),
    "logistic": (lambda rng, n: rng.logistic(size=n) * 3**0.5 / np.pi, lambda z: expit(z * np.pi / 3**0.5)),
    "heavy": (lambda rng, n: rng.standard_t(5, n) * 0.6**0.5, heavy),
}


def about(league):
    models = importlib.import_module(f"nocap.{league}.models")
    return models.SETTINGS[primary(league)], getattr(models, "BOWL_DOUBT", 0.0)


def seasons_of(league):
    """Every invented season, and the ones we count. The first two are never fitted on, because every team is new."""
    last = 2 + WINDOW[league] + TEST
    return range(1, last + 1), range(last - TEST + 1, last + 1)


def days_of(league, rng, homes, apart):
    """One season's games, as (day, home, away, neutral, bowl)."""
    shape, n = SHAPE[league], len(homes)
    if "days" in shape:
        for day in range(shape["days"]):
            order = rng.permutation(n)[: 2 * shape["games"]]
            yield from ((day, h, a, False, False) for h, a in zip(order[::2], order[1::2]))
        return
    outside = 2 if apart else shape["outside"]
    for week in range(shape["weeks"]):
        for again in range(2 if league == "cbb" else 1):  # college basketball plays twice a week
            order = rng.permutation(n)
            if shape["conferences"] > 1 and week >= outside:  # conference play: neighbors in this order share a conference
                order = order[np.argsort(homes[order], kind="stable")]
            if league == "nfl" and 4 <= week < 14:
                order = order[:-4]  # byes
            for h, a in zip(order[::2], order[1::2]):
                yield 7 * week + 3 * again, h, a, league == "cbb" and week < outside and rng.random() < 0.2, False
    if league == "cfb":
        order = rng.permutation(n)[:80]
        yield from ((100 + i // 3, h, a, True, True) for i, (h, a) in enumerate(zip(order[::2], order[1::2])))


def invent(league, seed, more=1.0, shocks=False, unseen=False, luck="normal", own_homes=True, apart=False, bowls=True):
    """Some seasons of a league, in the columns that the live code reads, with each game's true chance and true gap."""
    s, doubt = about(league)
    rng = np.random.default_rng([seed, zlib.crc32(league.encode())])
    draw, below = LUCK[luck]
    n, groups = SHAPE[league]["teams"], SHAPE[league]["conferences"]
    homes = np.arange(n) % groups
    names, count = list(range(n)), n
    strength = rng.normal(0, s.newcomer**0.5, n) + (rng.normal(0, s.newcomer**0.5, groups)[homes] if groups > 1 else 0)
    edge_size = (s.noise / s.home_games) ** 0.5 if own_homes and math.isfinite(s.home_games) else 0.0
    edges, quarterback = rng.normal(0, edge_size, n), np.zeros(n)
    rows, conferences, rosters = [], {}, {}
    for season in seasons_of(league)[0]:
        if season > 1:
            middle = np.bincount(homes, strength, groups) / np.bincount(homes, minlength=groups)
            size, points = np.full(n, s.summer), 0.0
            if league == "cbb":  # the only league with facts about rosters
                back, old = rng.beta(4, 5, n), rng.integers(n, size=n)
                rosters[season] = {names[i]: {"back": back[i], "from": {names[old[i]]: 0.15}, "skill_back": 0.0, "skill_new": 0.0} for i in range(n)}
                points = s.back * back + s.origin * 0.15 * (strength[old] - strength)
                points, size = points - points.mean(), size + np.maximum(s.turnover * (back.mean() - back), -s.summer / 2)
            strength = s.keep * strength + (1 - s.keep) * middle[homes] + points + rng.standard_normal(n) * np.sqrt(more * size)
            if groups > 1:  # two schools are replaced by new ones
                for i in rng.choice(n, 2, replace=False):
                    names[i], count = count, count + 1
                    strength[i] = middle[homes[i]] + rng.normal(0, (more * s.newcomer) ** 0.5)
                    edges[i] = rng.normal(0, edge_size)
                    rosters.get(season, {}).pop(names[i], None)
            edges = 0.9 * edges + rng.normal(0, edge_size * 0.19**0.5, n)
        conferences[season] = {names[i]: int(homes[i]) for i in range(n)}
        played, missing, today = np.full(n, -9), np.zeros(n), -1
        trade = rng.integers(20, 80, n) if shocks else np.full(n, 999)
        for day, h, a, neutral, bowl in days_of(league, rng, homes, apart):
            if day != today:
                gone = day - max(today, 0)
                strength = strength + rng.standard_normal(n) * (more * s.drift * gone) ** 0.5
                strength += (trade > today) * (trade <= day) * rng.standard_normal(n) * s.summer**0.5
                quarterback = 0.8 * quarterback + rng.normal(0, 1.5, n) * (s.news > 0)  # news that we do know
                missing = np.where(rng.random(n) < 0.8 ** (gone / 7), missing, unseen * (rng.random(n) < 0.3) * 0.35 * s.noise**0.5)
                today = day
            at_home = int(not neutral)
            real = strength[h] - strength[a] + at_home * (s.home + edges[h]) + s.tired * (int(played[a] == day - 1) - int(played[h] == day - 1))
            real += s.news * (quarterback[h] - quarterback[a]) - missing[h] + missing[a]
            real += bowls * bowl * rng.normal(0, doubt**0.5)
            rows.append((season, 365 * season + day, names[h], names[a], at_home, real, bowl, quarterback[h], quarterback[a], homes[h] == homes[a], day))
            played[[h, a]] = day
    games = pd.DataFrame(rows, columns=["season", "day", "home", "away", "at_home", "real_gap", "postseason", "home_news", "away_news", "neighbors", "days_in"])
    real = games["real_gap"].to_numpy()
    if league == "nhl":
        games["margin"], games["learn"], games["truth"] = goals(rng, real)
    else:
        games["margin"], games["truth"] = real + s.noise**0.5 * draw(rng, len(real)), below(real / s.noise**0.5)
    games["home_win"] = (games["margin"] > 0).astype(int)
    return games, conferences, rosters


def goals(rng, real):
    """Hockey scores: three goals a side on average, a near coin flip after a tie, and shots. Also what the ratings learn, and the true chance."""
    means = np.maximum(3 + np.array([real, -real]) / 2, 0.5)
    home, away = rng.poisson(means)
    after = expit(0.25 * real)
    extra = np.where(rng.random(len(real)) < after, 1, -1) * (home == away)
    margin = home - away + extra
    shots = real / GOALS_PER_SHOT + rng.normal(0, 9.5, len(real))
    chances = np.empty((2, 26, len(real)))
    chances[:, 0] = np.exp(-means)
    for k in range(1, 26):
        chances[:, k] = chances[:, k - 1] * means / k
    lower = np.cumsum(chances[1], axis=0) - chances[1]
    return margin, (1 - SHOTS) * margin + SHOTS * GOALS_PER_SHOT * shots, (chances[0] * lower).sum(axis=0) + after * (chances[0] * chances[1]).sum(axis=0)


def ranges(league, history, claim=1.0):
    """Each tested game with its true chance and the range that the live code gives. `claim` scales every variance but luck's, to break it on purpose."""
    s, doubt = about(league)
    s = replace(s, **{name: claim * getattr(s, name) for name in ("drift", "summer", "turnover", "newcomer")})
    games, tested = history[0], seasons_of(league)[1]
    rated, _ = backtest.rate(*history, s)
    results, weights = backtest.walk_forward(games, rated, tested, s.noise, WINDOW[league])
    slope = results["season"].map(lambda season: model.slope(weights[season], s.noise))
    home = results["season"].map(lambda season: weights[season][0]) / s.noise**0.5 * results["at_home"]
    results["variance"] += doubt * results["postseason"]
    fitted = [results["season"].map(lambda season, i=i: weights[season][i]) for i in (0, 1)]
    results["low"], results["high"] = model.range_around(league, results["p"], fitted, results["at_home"], results["gap"], results["variance"], s.noise)  # as served
    results["logistic_low"], results["logistic_high"] = range80(results["p"], results["variance"] * slope**2)
    reach, middle = Z80 * results["variance"] ** 0.5 * slope, slope * results["gap"] + home
    results["centered_low"], results["centered_high"] = expit(middle - reach), expit(middle + reach)
    # The slope that normal luck of this size implies, near 50%. It uses no fitted weight.
    results["steep_low"], results["steep_high"] = range80(results["p"], results["variance"] * 8 / np.pi / s.noise)
    # The same as "centered", but on the normal curve, which nears certainty sooner than the logistic one
    results["curve_low"], results["curve_high"] = (model.bell((middle + side * reach) / model.NORMAL) for side in (-1, 1))
    # A range of the wrong width, whose ratings are still right about points
    results["thin_low"], results["thin_high"] = model.range_around(league, results["p"], fitted, results["at_home"], results["gap"], results["variance"] / 4, s.noise)
    results["weight"] = results["season"].map(lambda season: weights[season][1])
    return results, weights, s


def measure(table, kind=""):
    """How often ranges hold the true chance, how often it is below or above for the favorite, and how wide they are."""
    favorite, low, high = table["p"] >= 0.5, table[f"{kind}low"], table[f"{kind}high"]
    below, above = table["truth"] < low, table["truth"] > high
    return {"inside": 1 - (below | above).mean(), "worse": below.where(favorite, above).mean(),
            "better": above.where(favorite, below).mean(), "width": 100 * (high - low).median()}


def run(job):
    """One invented history: its tested games, and the sums behind its shared errors."""
    league, world, seed, claim = job
    history = invent(league, seed, **WORLDS[world])
    table, weights, s = ranges(league, history, claim)
    pairs = shared_error.products(history, s, seasons_of(league)[1], shared_error.AHEAD.get(league, shared_error.DEFAULT_AHEAD), weights)
    keep = ["p", "low", "high", "truth", "variance", "postseason", "neighbors", "at_home", "days_in", "weight", "real_gap", "gap"]
    keep += [f"{kind}_{end}" for kind in ("logistic", "centered", "steep", "curve", "thin") for end in ("low", "high")]
    return table[keep], pairs[["top", "bottom", "win_top", "win_bottom"]].sum()


def row(tables, which=None, kind=""):
    """All the invented histories together, with the lowest and highest of any one."""
    parts = [t if which is None else t[which(t)] for t in tables]
    m, each = measure(pd.concat(parts), kind), [measure(part, kind)["inside"] for part in parts]
    return f"{m['inside']:.0%} ({min(each):.0%} to {max(each):.0%}) | {m['worse']:.0%} | {m['better']:.0%} | {m['width']:.0f}"


GROUPS = {
    "first 4 weeks": lambda t: t["days_in"] < 28, "later": lambda t: t["days_in"] >= 28,
    "surest third": lambda t: t["variance"] <= t["variance"].quantile(1 / 3), "least sure third": lambda t: t["variance"] > t["variance"].quantile(2 / 3),
    "favorite at 50% to 60%": lambda t: (t["p"] - 0.5).abs() < 0.1, "favorite at 60% to 80%": lambda t: (t["p"] - 0.5).abs().between(0.1, 0.3),
    "favorite above 80%": lambda t: (t["p"] - 0.5).abs() > 0.3, "favorite above 90%": lambda t: (t["p"] - 0.5).abs() > 0.4,
    "same conference": lambda t: t["neighbors"] & ~t["postseason"], "two conferences": lambda t: ~t["neighbors"] & ~t["postseason"],
    "neutral site, regular season": lambda t: (t["at_home"] == 0) & ~t["postseason"], "bowls": lambda t: t["postseason"],
}


def main(*args):
    leagues, asked = [a for a in args if a in LEAGUES] or LEAGUES, next((int(a) for a in args if a.isdigit()), None)
    seeds = {league: range(asked or HISTORIES.get(league, 12)) for league in leagues}
    jobs = [(league, world, seed, 1.0) for league in leagues for world in WORLDS if league in ONLY.get(world, LEAGUES) for seed in seeds[league]]
    jobs += [(league, "as claimed", seed, 0.25) for league in leagues for seed in seeds[league]]
    found = {}
    with ProcessPoolExecutor() as pool:
        for (league, world, _, claim), parts in zip(jobs, pool.map(run, jobs)):
            found.setdefault((league, world if claim == 1 else "WRONG ON PURPOSE: claims a quarter of the variance"), []).append(parts)
    head = "Range holds the true chance | Favorite truly worse | Truly better | Points wide"
    print(f"| League | Invented world | {head} | Shared error, margins / wins | Fitted weight |\n|---|---|---|---|---|---|---|---|")
    for (league, world), parts in found.items():
        tables, s = [t for t, _ in parts], sum(s for _, s in parts)
        error = f"{s['top'] / s['bottom']:.2f} / {s['win_top'] / s['win_bottom']:.2f}"
        print(f"| {league} | {world} | {row(tables)} | {error} | {pd.concat(tables)['weight'].mean():.2f} |")
        if world == "as claimed":
            print(f"| {league} | WRONG ON PURPOSE: half as wide | {row(tables, kind='thin_')} | {error} | |")
    print(f"\n| League | Games, as claimed | Share of games | {head} |\n|---|---|---|---|---|---|---|")
    for league in leagues:
        tables = [t for t, _ in found[league, "as claimed"]]
        for name, which in GROUPS.items():
            share = np.mean([which(t).mean() for t in tables])
            if 0.002 < share < 1:
                print(f"| {league} | {name} | {share:.1%} | {row(tables, which)} |")
    print(f"\n| League | Invented world | Range | {head} | Above 80%: holds | worse | better | wide |\n" + "|---" * 11 + "|")
    for (league, world), parts in found.items():
        for name, kind in (("logistic", "logistic_"), ("steep", "steep_"), ("centered", "centered_"), ("normal curve", "curve_")) if world in TRIED else ():
            tables = [t for t, _ in parts]
            print(f"| {league} | {world} | {name} | {row(tables, kind=kind)} | {row(tables, GROUPS['favorite above 80%'], kind)} |")


if __name__ == "__main__":
    main(*sys.argv[1:])
