"""Check the baseball ranges on invented seasons, where we know every true chance of winning.

    python experiments/mlb_ranges.py      # Needs no data. Ten invented histories for each world
    python experiments/mlb_ranges.py 4    # the same with four

Each team and each starting pitcher has a true level in runs. The live code rates them
from box scores and final scores, measures its own error as scripts/backtest.py does, and
builds each range. We then count how often the range holds the true chance. See
league_ranges.py for the other team sports.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

from league_ranges import row  # first, because it sets how many threads numpy uses

import numpy as np
import pandas as pd

from nocap.mlb import backtest, models, uncertainty
from nocap.mlb.ratings import Ratings, run_margin
from nocap.stats import expit, logit, range80

SEASONS, TESTED = range(2001, 2018), range(2014, 2018)
MEASURED = range(2004, 2018)  # seasons with a probability, so that each tested one has ten before it to measure our error on
HOME = 0.3  # runs
MODELS = [*models.MODELS, models.ENSEMBLE]
WORLDS = {  # sizes in runs for each game, as standard deviations. The first world's errors come out near the ones on our real card
    "as real as we could make it": {},
    "no change at the end of July": {"trades": 0.0},
    "twice the change at the end of July": {"trades": 0.76},
    "teams drift twice as fast": {"drift": 0.06},
    "pitchers change within a season": {"form": 0.02},
    "pitchers further apart": {"pitchers": 0.5},
    "one starter in ten is replaced late": {"swapped": 0.1},
    "news we miss": {"unseen": 0.35},
}


class Detailed(Ratings):
    """The live ratings, which also say what each starter is worth, so that one can be left unnamed."""

    def features(self, home, away, home_starter=None, away_starter=None):
        found = super().features(home, away, home_starter, away_starter)
        return {**found, "home_only": super().features(home, away, home_starter)["starter_diff"]}


def invent(seed, teams=0.6, pitchers=0.3, drift=0.03, trades=0.38, form=0.0, swapped=0.0, unseen=0.0):
    """Seasons of 162 games in series of three, in the columns that the live code reads, with each game's true chance."""
    rng = np.random.default_rng([seed, 9])
    level, skill = rng.normal(0, teams, 30), rng.normal(0, pitchers, (30, 5))
    names, count, rows = np.arange(150).reshape(30, 5), 150, []
    for season in SEASONS:
        level = 0.65 * level + rng.normal(0, teams * (1 - 0.65**2) ** 0.5, 30)
        skill = 0.85 * skill + rng.normal(0, pitchers * (1 - 0.85**2) ** 0.5, (30, 5))
        for t, k in zip(*np.nonzero(rng.random((30, 5)) < 0.25)):  # a quarter of the starters are new each year
            skill[t, k], names[t, k], count = rng.normal(0, pitchers), count, count + 1
        turn, missing = np.zeros(30, int), np.zeros(30)
        days = pd.date_range(f"{season}-04-01", periods=180)
        for i, day in enumerate(days):
            if i % 10 == 9:
                continue  # a day off
            if i % 10 % 3 == 0:
                order = rng.permutation(30)
            level = level + rng.normal(0, drift, 30)
            skill = skill + rng.normal(0, form, (30, 5))
            if day.month == 8 and day.day == 1:
                level = level + rng.normal(0, trades, 30)
            missing = np.where(rng.random(30) < 0.9, missing, rng.normal(0, unseen, 30))
            date = season * 10000 + day.month * 100 + day.day
            for h, a in zip(order[:15], order[15:]):
                for _ in range(1 + (rng.random() < 0.015)):  # a few doubleheaders
                    who = turn[[h, a]] % 5
                    turn[[h, a]] += 1
                    pitching = [(rng.integers(5) if rng.random() < swapped else k) for k in who]
                    real = level[h] - level[a] + skill[h, pitching[0]] - skill[a, pitching[1]] + missing[h] - missing[a]
                    rows.append((date, season, h, a, names[h, who[0]], names[a, who[1]], names[h, pitching[0]], names[a, pitching[1]], real,
                                 skill[h, pitching[0]], skill[a, pitching[1]]))
    games = pd.DataFrame(rows, columns=["date", "season", "home", "away", "home_starter", "away_starter", "home_used", "away_used", "real", "home_skill", "away_skill"])
    return scores(rng, games).assign(known_on=games["date"])


def scores(rng, games):
    """Runs, which are far more spread out than a Poisson count, a near coin flip after a tie, and box scores that are less down to luck."""
    n, spread, edge = len(games), 4.0, games["real"].to_numpy() + HOME
    means = np.maximum(4.5 + np.array([edge, -edge]) / 2, 1)
    home, away = rng.poisson(rng.gamma(spread, means / spread))
    after = expit(0.1 * edge)
    chances = np.empty((2, 40, n))
    chances[:, 0] = (spread / (spread + means)) ** spread
    for k in range(1, 40):
        chances[:, k] = chances[:, k - 1] * (k - 1 + spread) / k * means / (spread + means)
    lower = np.cumsum(chances[1], axis=0) - chances[1]
    extra = np.where(rng.random(n) < after, 1, -1) * (home == away)
    games["home_runs"], games["away_runs"] = home + (extra > 0), away + (extra < 0)
    games["home_win"] = (games["home_runs"] > games["away_runs"]).astype(int)
    games["truth"] = (chances[0] * lower).sum(axis=0) + after * (chances[0] * chances[1]).sum(axis=0)
    # Box scores with the same expected margin. Singles and strikeouts stand for everything, in amounts that need not be whole
    box = edge + 0.6 * (home - away - edge) + rng.normal(0, 2, n)
    for side, sign, other in (("home", 1, "away"), ("away", -1, "home")):
        allowed = 1 - games[f"{side}_skill"] + rng.normal(0, 1.75, n)
        games[f"{side}_h"], games[f"{side}_outs"] = 9 + sign * box / 2 / 0.47, 27
        games[f"{side}_ab"], games[f"{other}_k"] = games[f"{side}_h"] + 27, -4.5 * allowed
        for empty in ("d", "t", "hr", "bb", "hbp"):
            games[f"{side}_{empty}"] = 0
    return games


def run(job):
    """One invented history: its tested games with each model's range, for two, one, and no named starters, and our measured error."""
    world, seed = job
    games = invent(seed, **WORLDS[world])
    # The ratings learn from the pitcher who started, and a prediction knows the one who was named.
    actual = games.assign(home_starter=games["home_used"], away_starter=games["away_used"])
    with patch.object(backtest, "Ratings", Detailed):
        daily, _ = backtest.build_features(actual)
        monthly, _ = backtest.build_features(actual, wait="month")
    results = backtest.walk_forward(actual, daily, MEASURED, used=monthly)
    unnamed = backtest.walk_forward(actual, daily, TESTED, used=daily.assign(starter_diff=0.0))
    hidden = backtest.walk_forward(actual, daily, MEASURED, used=monthly.assign(starter_diff=0.0))
    one = backtest.walk_forward(actual, daily, TESTED, used=daily.assign(starter_diff=daily["home_only"]))
    fresh = backtest.walk_forward(actual, daily, TESTED)
    runs = uncertainty.shared_misses(results, games.loc[results.index].apply(run_margin, axis=1) - monthly.loc[results.index, "run_diff"])
    late = uncertainty.is_late(fresh["date"] // 100 % 100)
    rows, found = [], []
    for name in MODELS:
        wins, blind = (uncertainty.shared_misses(r, uncertainty.win_misses(r, name)) for r in (results, hidden))
        starters = name in ("mlb-runs-starters", models.ENSEMBLE)
        spread = {s: uncertainty.variances(wins, runs, range(s - 10, s)) for s in TESTED}
        spare = {s: max(uncertainty.variances(blind, runs, range(s - 10, s))["starter"], spread[s]["starter"]) for s in TESTED}
        size = pd.DataFrame(spread).T
        team = np.where(late, fresh["season"].map(size["team_from_august"]), fresh["season"].map(size["team_through_july"]))
        named, nameless = fresh["season"].map(size["starter"]), fresh["season"].map(spare)
        cases = [("two named", fresh, 2 * named)]
        if starters:
            cases += [("one named", one, named + nameless), ("none named", unnamed, 2 * nameless)]
        cases.append(("two named, ratings held for a month", results.loc[fresh.index], 2 * named))
        for case, table, pitchers in cases:
            variance = 2 * team + pitchers
            low, high = range80(table[name], variance)
            part = pd.DataFrame({"model": name, "case": case if starters or "held" in case else "no starters used", "p": table[name], "low": low, "high": high, "variance": variance,
                                 "truth": games.loc[fresh.index, "truth"], "month": fresh["date"] // 100 % 100})
            rows.append(part)
        found.append({"model": name, **size.mean(), "starter_unnamed": np.mean(list(spare.values()))})
    return pd.concat(rows, ignore_index=True), pd.DataFrame(found)


def main(seeds=10):
    jobs, found = [(world, seed) for world in WORLDS for seed in range(int(seeds))], {}
    with ProcessPoolExecutor() as pool:
        for (world, _), parts in zip(jobs, pool.map(run, jobs)):
            found.setdefault(world, []).append(parts)
    head = "Range holds the true chance | Favorite truly worse | Truly better | Points wide"
    main_model, usual = "mlb-runs-starters", next(iter(WORLDS))

    def only(tables, model, case):
        return [t[(t["model"] == model) & (t["case"] == case)] for t in tables]

    print(f"| Invented world | {head} | Real error over claimed |\n|---|---|---|---|---|---|")
    for world, parts in found.items():
        tables = only([t for t, _ in parts], main_model, "two named")
        real = np.mean([((logit(t["truth"]) - logit(t["p"])) ** 2).mean() / t["variance"].mean() for t in tables])
        print(f"| {world} | {row(tables)} | {real:.2f} |")
    print(f"\n| Model | Case, in the first world | {head} |\n|---|---|---|---|---|---|")
    tables = [t for t, _ in found[usual]]
    for model in MODELS:
        for case in tables[0].loc[tables[0]["model"] == model, "case"].unique():
            print(f"| {model} | {case} | {row(only(tables, model, case))} |")
    for name, which in {"April": lambda t: t["month"] == 4, "May and June": lambda t: t["month"].isin([5, 6]), "July": lambda t: t["month"] == 7, "August": lambda t: t["month"] == 8,
                        "September": lambda t: t["month"] == 9, "favorite at 50% to 60%": lambda t: (t["p"] - 0.5).abs() < 0.1, "favorite above 60%": lambda t: (t["p"] - 0.5).abs() >= 0.1}.items():
        print(f"| {main_model} | {name} | {row(only(tables, main_model, 'two named'), which)} |")
    print("\n| Model | Team through July | From August | Named starter | Unnamed starter |\n|---|---|---|---|---|")
    for _, r in pd.concat([f for _, f in found[usual]]).groupby("model", sort=False).mean().iterrows():
        print(f"| {r.name} | " + " | ".join(f"{v:.3f}" for v in r) + " |")


if __name__ == "__main__":
    main(*sys.argv[1:])
