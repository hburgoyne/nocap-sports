"""What scripts/ranges.py runs for tennis: how wrong the ratings really are about players, over what the ranges claim.

It splits the answer in every way that could hide a problem, and prints tables for
docs/tennis-ranges.md. Groups go by the first match of each pair. These results are about
the average size of our error. They cannot show how often one range holds the truth,
because nobody sees a true chance. experiments/tennis_ranges.py tests that on invented matches.
"""

import numpy as np
import pandas as pd
from ranges import share
from tennis import played_before

from nocap.tennis import backtest, data, models
from nocap.tennis.predictor import chance

LONGEST = 56  # days
FEW = 400  # matches with a later one. Below this, or with an interval wider than WIDE, a row says little
WIDE = 1.0
LAYOFF = 60  # days


def main(tour):
    settings, wider = models.SETTINGS[tour], models.WIDER[tour]
    matches = data.load(tour, range(data.FIRST_SEASON, max(models.TEST_SEASONS) + 1))
    rated, _ = backtest.rate(matches, settings)
    x = backtest.features(rated["gap"], rated["variance"], matches["five"], settings.noise)
    _, weights = backtest.walk_forward(matches, x, models.TEST_SEASONS, models.FIT_SEASONS)
    firsts, pairs = backtest.pairs(matches, settings, weights, models.TEST_SEASONS, LONGEST)
    pairs["top"] /= wider  # on wins, the same factor is in the luck too, and cancels
    about = matches.assign(fewest=played_before(matches), away=longest_break(matches)).join(firsts[["gap", "variance", "miss2"]])
    weight = {name: about["season"].map(lambda s, i=i: weights[s][i] if s in weights else np.nan) for i, name in enumerate(("gap", "five"))}
    _, (low, high) = chance(about["gap"], about["variance"], about["five"], settings, weight)
    about["weight"], about["width"] = weight["gap"], 100 * (high - low)
    event = about["event_id"].astype("category").cat.codes.to_numpy()
    pairs["event"], pairs["later_event"] = event[pairs["match"]], event[pairs["later"]]
    main_draw = about["main"].to_numpy()
    pairs["later_main"] = main_draw[pairs["later"]]
    for name, seasons in (("Practice", models.PRACTICE_SEASONS), ("Later", models.UNSEEN_SEASONS)):
        report(tour, f"{models.TOURS[tour]}, {min(seasons)}-{max(seasons)} ({name.lower()} seasons)", about, pairs, seasons)


def longest_break(matches):
    """Days since the last match in our data, for whichever player has been away longer. Nobody's first match counts as a break."""
    last, found = {}, []
    for day, a, b in zip(matches["day"], matches["a"], matches["b"]):
        found.append(max(day - last.get(a, day), day - last.get(b, day)))
        last[a] = last[b] = day
    return found


def splits(about):
    yield "Draw", about["main"].map({True: "main", False: "qualifying"})
    yield "Surface", about["surface"].fillna("unknown")
    yield "Format", about["five"].map({True: "best of five", False: "best of three"})
    yield "Matches before (the less experienced player)", pd.cut(about["fewest"], [-1, 0, 9, 49, 9999], labels=["0", "1 to 9", "10 to 49", "50 or more"])
    yield "Longest break", pd.Series(np.where(about["away"] > LAYOFF, f"over {LAYOFF} days", f"{LAYOFF} days or less"), about.index)
    yield "How sure the ratings are", pd.qcut(about["variance"], 3, labels=["most", "middle", "least"])


def report(tour, title, about, every, seasons):
    about = about[about["season"].isin(seasons)]
    first = every[every["season"].isin(seasons)]
    crossing = first["later_season"].isin(seasons)
    allowed = first[crossing]
    pairs = allowed[allowed["days"] <= backtest.AHEAD]
    print(f"\n### {title}\n")
    print(f"{len(about):,} matches, {1 - about.index.isin(pairs['match']).mean():.1%} of them with no later match within {backtest.AHEAD} days. "
          f"The rule that both matches must be in these seasons removes {(~crossing & (first['days'] <= backtest.AHEAD)).sum():,} pairs"
          f" and moves margins from {share(first[first['days'] <= backtest.AHEAD])[0]:.3f} to {share(pairs)[0]:.3f}.\n")
    scale = models.SETTINGS[tour]
    expected = scale.noise * about["five"].map({True: scale.five, False: 1}) + about["variance"]
    print(f"Typical gap {(about['gap']**2).mean()**0.5:.1f} points, weight {about['weight'].mean():.2f}, and misses squared over what we expect {(about['miss2'] / expected).mean():.3f}.\n")
    print("| First match of the pair | Matches | Pairs | Margins | Wins | Typical range, points wide |\n|---|---|---|---|---|---|")
    row("**All**", about, pairs)
    for split, groups in splits(about):
        for name in (groups.cat.categories if hasattr(groups, "cat") else sorted(groups.unique())):
            part = about[groups == name]
            row(f"{split}: {name}", part, pairs[pairs["match"].isin(part.index)])
    print("\n| Which later matches count | Matches with one | Pairs | Margins | Wins |\n|---|---|---|---|---|")
    same = pairs["event"] == pairs["later_event"]
    both_main = pairs["match"].map(about["main"]) & pairs["later_main"]
    for name, part in (
        *((f"All, {days} days", allowed[allowed["days"] <= days]) for days in (7, 14, 28, 56)),
        ("Both in a main draw", pairs[both_main]), ("Same tournament", pairs[same]), ("Another tournament", pairs[~same]),
        ("Another tournament, both in a main draw", pairs[~same & both_main]), ("Each player's next match only", pairs[pairs["next"]]),
    ):
        print(f"| {name} | {part['match'].nunique():,} | {len(part):,} | {cell(part)} | {cell(part, 'win_')} |")
    for kind, prefix in (("margins", ""), ("wins", "win_")):
        without = [ratio(pairs[pairs["season"] != s], prefix) for s in seasons]
        low, high = by_event(pairs, prefix)
        print(f"\nRobustness, {kind}: leaving out one season at a time gives {min(without):.2f} to {max(without):.2f}. "
              f"Redrawing whole tournaments instead of seasons gives {low:.2f} to {high:.2f}.")


def row(name, part, pairs):
    print(f"| {name} | {len(part):,} | {len(pairs):,} | {cell(pairs)} | {cell(pairs, 'win_')} | {part['width'].median():.0f} |")


def ratio(pairs, prefix=""):
    return pairs[f"{prefix}top"].sum() / pairs[f"{prefix}bottom"].sum()


def cell(pairs, prefix=""):
    if pairs["season"].nunique() < 2:
        return "too few"
    found, low, high = share(pairs, prefix)
    return f"{found:.2f} ({low:.2f} to {high:.2f})" + ("*" if pairs["match"].nunique() < FEW or high - low > WIDE else "")


def by_event(pairs, prefix="", draws=2000):
    """A 95% interval from redrawing tournaments. A pair that spans two counts as often as both were drawn."""
    both = pairs.groupby(["event", "later_event"])[[f"{prefix}top", f"{prefix}bottom"]].sum().reset_index()
    a, b = np.unique(both[["event", "later_event"]].to_numpy(), return_inverse=True)[1].reshape(-1, 2).T
    rng, size, found = np.random.default_rng(0), max(a.max(), b.max()) + 1, []
    for _ in range(draws):
        drawn = np.bincount(rng.integers(size, size=size), minlength=size)
        times = np.where(a == b, drawn[a], drawn[a] * drawn[b])
        found.append((times @ both[f"{prefix}top"]) / (times @ both[f"{prefix}bottom"]))
    return np.quantile(found, [0.025, 0.975])
