"""Questions that PR 39 asked about the tennis models, answered on real matches. Prints totals only.

    python experiments/tennis.py atp breaks   # are we more wrong about a player who is back from a long break?
    python experiments/tennis.py atp grass    # are the ranges too wide on grass?
    python experiments/tennis.py atp tails    # are big surprises more common than we assume?
    python experiments/tennis.py atp power    # how many new matches it takes to confirm the private challenger
    python experiments/tennis.py atp freeze   # the challenger's weights, fitted as the published ones are

Practice seasons choose. Seasons since 2023 were examined before, so they only show whether a finding holds.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from nocap.scoring import log_loss
from nocap.tennis import backtest, data, models
from nocap.tennis.challenger import BREAK, Memory
from nocap.tennis.predictor import DAY_ONE, chance

PERIODS = {"2011-2022": models.PRACTICE_SEASONS, "2023-2026": models.UNSEEN_SEASONS}
STEPS = {0: "first match back", 1: "second", 2: "third", 3: "4th to 6th", 4: "4th to 6th", 5: "4th to 6th"}
SIZES, LEFT = np.arange(0, 301, 5), (0.25, 0.5, 0.75, 0.9)


def prepare(tour):
    """Every match with what the published model said about it, and every pair of matches that share a player."""
    settings = models.SETTINGS[tour]
    m = data.load(tour, range(data.FIRST_SEASON, max(models.TEST_SEASONS) + 1))
    rated, _ = backtest.rate(m, settings)
    x = backtest.features(rated["gap"], rated["variance"], m["five"], settings.noise)
    p, weights = backtest.walk_forward(m, x, models.TEST_SEASONS, models.FIT_SEASONS)
    m = m.join(rated).assign(p=p, miss=m["share"] + settings.win * (2 * m["home_win"] - 1) - rated["gap"])
    m["luck"] = settings.noise * np.where(m["five"], settings.five, 1)
    return m, weights, x


def find_pairs(tour, m, weights):
    """Pairs within each period, in points squared: the product of both misses, less what the ratings claim for it, is our extra error."""
    found = pd.concat([backtest.pairs(m, models.SETTINGS[tour], weights, seasons)[1].assign(period=name) for name, seasons in PERIODS.items()])
    found["top"] /= models.WIDER[tour]
    found["claimed"] = found["bottom"] ** 0.5
    found["extra"] = found["top"] / found["claimed"] - found["claimed"]
    found["elsewhere"] = m["event_id"].to_numpy()[found["match"]] != m["event_id"].to_numpy()[found["later"]]
    return found.reset_index(drop=True)


def redrawn(part, statistic, draws=1000):
    """A statistic of sums by season, with a 95% interval from redrawing seasons."""
    by = part.groupby("season").sum().to_numpy()
    picks = np.random.default_rng(0).integers(len(by), size=(draws, len(by)))
    low, high = np.nanquantile(statistic(by[picks].sum(axis=1).T), [0.025, 0.975])
    return f"{statistic(by.sum(axis=0)):.2f} ({low:.2f} to {high:.2f})"


def ratio(part, kind=""):
    return redrawn(part[["season", f"{kind}top", f"{kind}bottom"]], lambda sums: sums[0] / sums[1])


def average(seasons, values):
    return redrawn(pd.DataFrame({"season": seasons, "sum": values, "n": 1.0}), lambda sums: sums[0] / sums[1])


def table(*columns):
    print("\n| " + " | ".join(columns) + " |\n|" + "---|" * len(columns))


# ---------- long breaks ----------


def gap_kind(last, day, played):
    """Why a player may have been away, as far as the calendar and our own data can say. It is never proof of an injury."""
    if played < 10:
        return "under 10 matches before"
    first, now = (DAY_ONE + timedelta(days=int(d)) for d in (last, day))
    off = sum(max(0, (min(now, date(y + 1, 1, 1)) - max(first, date(y, 11, 15))).days) for y in range(first.year - 1, now.year + 1))
    return "off-season" if day - last - off <= BREAK else "absence in season"


def returns(m):
    """{(match, player): (matches since the break, kind of break)} for a player's first six matches back."""
    memory, kinds, played, found = Memory(), {}, {}, {}
    for day, today in m.groupby("day", sort=True):
        rows = list(zip(today.index, today["a"], today["b"], today["home_win"]))
        for i, a, b, _ in rows:
            for p in (a, b):
                if memory.away(p, day):
                    kinds[p] = gap_kind(memory.last[p], day, played[p])
                if (back := memory.matches_back(p, day)) is not None and back <= max(STEPS):
                    found[i, p] = (back, kinds[p])
        for _, a, b, won in rows:
            memory.learn(a, b, day, bool(won))
            for p in (a, b):
                played[p] = played.get(p, 0) + 1
    return found


def breaks(tour):
    m, weights, _ = prepare(tour)
    found, pairs = returns(m), find_pairs(tour, m, weights)
    nothing = (np.nan, None)
    marks = [found.get(key, nothing) for key in zip(pairs["match"], pairs["player"])]
    pairs["back"], pairs["kind"] = zip(*marks)
    side = pd.DataFrame([(i, back, kind, m["season"].at[i], m["miss"].at[i] * (1 if m["a"].at[i] == p else -1)) for (i, p), (back, kind) in found.items()],
                        columns=["match", "back", "kind", "season", "miss"])
    table("Seasons", "Break", "Match since", "Matches", "Pairs", "Result against the rating, points", "Claimed error squared", "Extra error squared", "Shared error, margins", "Wins, another tournament")
    for period, seasons in PERIODS.items():
        for kind in ("any", "off-season", "absence in season", "under 10 matches before"):
            for step in dict.fromkeys(STEPS.values()):
                a = side[side["season"].isin(seasons) & (side["back"].map(STEPS) == step) & ((side["kind"] == kind) | (kind == "any"))]
                b = pairs[(pairs["period"] == period) & (pairs["back"].map(STEPS) == step) & ((pairs["kind"] == kind) | (kind == "any"))]
                print(f"| {period} | {kind} | {step} | {len(a):,} | {len(b):,} | {average(a['season'], a['miss'])} | {b['claimed'].mean():.0f} "
                      f"| {average(b['season'], b['extra'])} | {ratio(b)} | {ratio(b[b['elsewhere']], 'win_')} |")
    rest = pairs[pairs["back"].isna() & pairs["player"].notna()]
    for period, part in rest.groupby("period"):
        print(f"| {period} | no recent break | | | {len(part):,} | | {part['claimed'].mean():.0f} | {average(part['season'], part['extra'])} | {ratio(part)} | {ratio(part[part['elsewhere']], 'win_')} |")
    practice = pairs[pairs["back"].notna() & (pairs["period"] == "2011-2022")]
    print("\nExtra variance for the first match back, and the share left after each match, that fit best on 2011-2022:")
    best = {}
    for left in LEFT:
        shape = left ** practice["back"]
        size = max(0.0, (practice["extra"] * shape).sum() / (shape**2).sum())
        best[left] = (((practice["extra"] - size * shape) ** 2).sum(), size)
        print(f"  {left}: {size:.1f}, squared miss against none {best[left][0] - (practice['extra'] ** 2).sum():,.0f}")
    left = min(best, key=best.get)
    size = best[left][1]
    print(f"Best: {size:.1f} and {left}")
    settings = models.SETTINGS[tour]
    weight = {name: m["season"].map(lambda s, i=i: weights[s][i] if s in weights else np.nan) for i, name in enumerate(("gap", "five"))}
    wide = m["variance"] + pd.Series(0.0, m.index).add(pd.Series({key: size * left**back for key, (back, _) in found.items()}).groupby(level=0).sum(), fill_value=0)
    table("Seasons", "Match since", "Shared error now", "With the wider range", "Width now, points", "Wider")
    for period, seasons in PERIODS.items():
        for step in dict.fromkeys(STEPS.values()):
            b = pairs[(pairs["period"] == period) & (pairs["back"].map(STEPS) == step)]
            more = size * left ** b["back"]
            after = b.assign(top=b["top"] / b["claimed"] * (b["claimed"] + more), bottom=(b["claimed"] + more) ** 2)
            at = m.loc[sorted({i for (i, _), (back, _) in found.items() if STEPS[back] == step and m["season"].at[i] in seasons})]
            widths = []
            for variance in (at["variance"], wide[at.index]):
                _, (low, high) = chance(at["gap"], variance, at["five"], settings, {k: v[at.index] for k, v in weight.items()})
                _, (now_low, now_high) = chance(at["gap"], at["variance"], at["five"], settings, {k: v[at.index] for k, v in weight.items()})
                widths.append(100 * (high - low).median())
            print(f"| {period} | {step} | {ratio(b)} | {ratio(after)} | {widths[0]:.1f} | {widths[1]:.1f} |")


# ---------- grass ----------


def grass(tour):
    m, weights, _ = prepare(tour)
    pairs = find_pairs(tour, m, weights)
    surface, month = m["surface"].fillna("unknown").to_numpy(), pd.to_datetime(m["date"]).dt.month.to_numpy()
    pairs["first"], pairs["second"], pairs["month"] = surface[pairs["match"]], surface[pairs["later"]], month[pairs["match"]]
    other = pairs[pairs["elsewhere"]]
    table("Seasons", "Pairs from different tournaments", "Pairs", "Claimed error squared", "Extra error squared", "Shared error, margins", "Wins")
    for period in PERIODS:
        part = other[other["period"] == period]
        rows = {f"{a}, then {b}": part[(part["first"] == a) & (part["second"] == b)] for a in ("hard", "clay", "grass") for b in ("hard", "clay", "grass")}
        summer = part["month"].isin([6, 7])
        rows |= {"first on grass": part[part["first"] == "grass"], "first on clay or hard, June and July": part[summer & (part["first"] != "grass")],
                 "first on clay or hard, other months": part[~summer & (part["first"] != "grass")]}
        for name, rows_of in rows.items():
            if rows_of["season"].nunique() > 1:
                few = "*" if len(rows_of) < 2000 else ""
                print(f"| {period} | {name}{few} | {len(rows_of):,} | {rows_of['claimed'].mean():.0f} | {average(rows_of['season'], rows_of['extra'])} | {ratio(rows_of)} | {ratio(rows_of, 'win_')} |")


# ---------- surprises ----------


CUTS = (1.0, 1.645, 2.0, 2.5, 3.0)


def tail_row(name, z):
    """How often a result misses by more than so many typical misses, where typical is this group's own, and the shape's kurtosis."""
    z = z / (z**2).mean() ** 0.5
    return f"| {name} | {len(z):,} | " + " | ".join(f"{100 * (z.abs() > cut).mean():.2f}%" for cut in CUTS) + f" | {(z**4).mean():.2f} | {np.quantile(z.abs(), 0.99):.2f} |"


def tail_header():
    table("Matches", "Number", *(f"Beyond {cut}" for cut in CUTS), "Kurtosis", "99th percentile")


def tails(tour):
    m, _, _ = prepare(tour)
    z = m["miss"] / (m["luck"] + m["variance"]) ** 0.5
    tail_header()
    for period, seasons in PERIODS.items():
        inside = m["season"].isin(seasons)
        groups = {"all": inside, **{s: inside & (m["surface"] == s) for s in ("hard", "clay", "grass")},
                  "best of five": inside & m["five"], "best of three": inside & ~m["five"],
                  "even matches (50% to 60%)": inside & ((m["p"] - 0.5).abs() < 0.1), "favorite over 80%": inside & ((m["p"] - 0.5).abs() > 0.3)}
        for name, which in groups.items():
            if which.sum() > 100:
                print(tail_row(f"{period}, {name}", z[which]))
    print("\nexperiments/tennis_ranges.py prints the same for the invented tours.")


# ---------- the challenger ----------


def added(m):
    memory, rows = Memory(), []
    for day, today in m.groupby("day", sort=True):
        rows += [memory.features(a, b, day) for a, b in zip(today["a"], today["b"])]
        for a, b, won in zip(today["a"], today["b"], today["home_win"]):
            memory.learn(a, b, day, bool(won))
    return np.array(rows)


def power(tour):
    """From practice seasons only: how much the gain varies between tournaments, and so how many new matches would confirm it."""
    m, _, x = prepare(tour)
    now = backtest.walk_forward(m, x, models.PRACTICE_SEASONS, models.FIT_SEASONS)[0]
    new = backtest.walk_forward(m, np.column_stack([x, added(m)]), models.PRACTICE_SEASONS, models.FIT_SEASONS)[0]
    t = m.assign(gain=log_loss(now, m["home_win"]) - log_loss(new, m["home_win"]))[m["main"] & now.notna()]
    by = t.groupby("event_id")["gain"].agg(["sum", "count"])
    mean = t["gain"].mean()
    spread = (((by["sum"] - mean * by["count"]) ** 2).sum() / by["count"].sum()) ** 0.5  # per match, allowing for tournaments
    print(f"{tour}: gain {1000 * mean:.2f} thousandths over {len(t):,} matches in {len(by)} tournaments. Typical spread for one match {spread:.4f}, {t['gain'].std():.4f} if matches were independent.")
    season = m[m["main"] & m["season"].isin(models.UNSEEN_SEASONS)].groupby("season").size().mean()
    for true in (mean, 0.0005, 0.002):
        for z, chance_of in ((1.96, "half"), (2.80, "80%")):
            needed = (z * spread / true) ** 2
            print(f"  True gain {1000 * true:.2f}: {needed:,.0f} matches, or {needed / season:.1f} seasons of {season:,.0f}, for a {chance_of} chance that the 95% interval is above zero")
    for n in (season, 2 * season, 3 * season):
        print(f"  After {n:,.0f} matches: interval of plus or minus {1000 * 1.96 * spread / n**0.5:.2f} thousandths")


def freeze(tour):
    m, _, x = prepare(tour)
    after = max(models.TEST_SEASONS) + 1
    for name, columns in (("published", x), ("challenger", np.column_stack([x, added(m)]))):
        weights = backtest.walk_forward(m, columns, [after], models.FIT_SEASONS)[1][after]
        print(f"{tour} {name}: {[round(float(w), 5) for w in weights]}")


CHECKS = {"breaks": breaks, "grass": grass, "tails": tails, "power": power, "freeze": freeze}
