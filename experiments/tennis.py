"""Try ideas for the tennis models on 2011-2022, and print rows for the log.

    python experiments/tennis.py atp              # every idea, or wta
    python experiments/tennis.py atp surface win  # ideas whose names start with these words
    python experiments/tennis.py atp starts       # what the source's start times look like, in every season
    python experiments/tennis.py atp breaks       # or grass, tails, power, freeze: see tennis_followup.py

Needs a data key (see nocap/acesapi.py) or our private archive. Ideas never load a later season.
"""

import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np
import pandas as pd

import tennis_followup

from nocap.scoring import compare, log_loss
from nocap.tennis import backtest, data, models
from nocap.tennis.challenger import Memory

LATE = range(2020, 2023)


def elo(m, surface_share=0.0):
    """Plain Elo from wins, as commonly published for tennis: each player moves less after more matches."""
    rating, played, out = defaultdict(lambda: 1500.0), defaultdict(int), []
    for _, today in m.groupby("day", sort=True):
        today = list(zip(today["a"], today["b"], today["surface"], today["home_win"]))
        for a, b, s, _ in today:
            out.append((1 - surface_share) * (rating[a] - rating[b]) + surface_share * (rating[a, s] - rating[b, s]))
        for a, b, s, won in today:
            for x, y in ((a, b), ((a, s), (b, s))):
                miss = won - 1 / (1 + 10 ** ((rating[y] - rating[x]) / 400))
                for who, sign in ((x, 1), (y, -1)):
                    rating[who] += sign * 250 / (played[who] + 5) ** 0.4 * miss
                    played[who] += 1
    gap = np.array(out) / 400
    return np.column_stack([gap, gap * m["five"]])


def history(m, every):
    """For each match and player: days since the last match, games played in the last three days, past meetings, and a recent retirement."""
    memory, games, hurt = Memory(), defaultdict(list), {}
    stops = defaultdict(list)
    for day, a, b, outcome, won in every:
        stops[day].append((a if won == b else b) if outcome in ("retired", "walkover") else None)
    rows, stop_days = [], sorted(stops)
    at = 0
    for day, today in m.groupby("day", sort=True):
        while at < len(stop_days) and stop_days[at] < day:
            hurt |= {p: stop_days[at] for p in stops[stop_days[at]] if p}
            at += 1
        for a, b in zip(today["a"], today["b"]):
            away, met = memory.features(a, b, day)
            rows.append({
                "away": away, "met": met,
                "tired": sum(s * sum(g for d, g in games[p][-4:] if day - d <= 3) for p, s in ((a, 1), (b, -1))) / 30,
                "hurt": sum(s * (day - hurt.get(p, -999) <= 30) for p, s in ((a, 1), (b, -1))),
            })
        for a, b, g, won in zip(today["a"], today["b"], today["a_games"] + today["b_games"], today["home_win"]):
            for p in (a, b):
                games[p].append((day, g))
            memory.learn(a, b, day, bool(won))
    return pd.DataFrame(rows, index=m.index)


def ideas(s):
    def setting(**change):
        return lambda m, h: (replace(s, **change), None)

    def column(name):
        return lambda m, h: (s, h[name].to_numpy()[:, None])

    return {
        "elo-overall": ("Plain Elo from wins, no surfaces", lambda m, h: elo(m)),
        "elo-blend": ("Plain Elo, half overall and half on this surface", lambda m, h: elo(m, 0.5)),
        "surface-none": ("Ignore the surface", setting(surface=0, surface_drift=0)),
        "surface-half": ("Half as much room for surface differences", setting(surface=s.surface / 2)),
        "surface-double": ("Twice as much", setting(surface=s.surface * 2)),
        "learn-games-only": ("Learn from games won, not who won", setting(win=0)),
        "learn-mostly-wins": ("Learn almost only from who won", setting(win=150, noise=s.noise * 25, newcomer=s.newcomer * 25, start=s.start * 5, drift=s.drift * 25, surface=s.surface * 25, surface_drift=s.surface_drift * 25)),
        "drift-half": ("Players change half as fast", setting(drift=s.drift / 2)),
        "drift-double": ("Twice as fast", setting(drift=s.drift * 2)),
        "newcomer-average": ("Newcomers start at the tour average", setting(start=0)),
        "five-same": ("Treat best-of-five like best-of-three", "no five"),
        "layoff": ("No match for over 60 days", column("away")),
        "tired": ("Games played in the last three days", column("tired")),
        "head-to-head": ("Past meetings, beyond what the ratings learned", column("met")),
        "hurt": ("Retired or withdrew in the last 30 days", column("hurt")),
        "layoff-and-meetings": ("`layoff` and `head-to-head` together", lambda m, h: (s, h[["away", "met"]].to_numpy())),
        "change-on-surfaces-slow": ("Surface differences change at the slower tour's pace", setting(surface_drift=0.003)),
        "change-on-surfaces-fast": ("At the faster tour's", setting(surface_drift=0.1)),
        "favorites-curve": ("Let heavy favorites follow a different curve", "cube"),
        "fit-3-seasons": ("Fit the weights on 3 seasons, not 5", 3),
        "fit-10-seasons": ("On 10", 10),
    }


def prepare(tour):
    m = data.load(tour, range(data.FIRST_SEASON, max(models.PRACTICE_SEASONS) + 1))
    raw = pd.concat([data.read(tour, s) for s in range(data.FIRST_SEASON, max(models.PRACTICE_SEASONS) + 1)])
    raw = raw.assign(day=(pd.to_datetime(raw["date"]) - pd.Timestamp("2000-01-01")).dt.days)
    return m, history(m, list(zip(raw["day"], raw["a"], raw["b"], raw["outcome"], raw["winner"])))


def attempt(job):
    tour, name = job
    m, h = prepare(tour)
    s, window, extra = models.SETTINGS[tour], models.FIT_SEASONS, None
    how = ideas(s)[name][1] if name else None
    if callable(how):
        found = how(m, h)
        s, extra = found if isinstance(found, tuple) else (None, found)
    elif isinstance(how, int):
        window = how
    if s is None:
        x = extra
    else:
        rated, _ = backtest.rate(m, s)
        x = backtest.features(rated["gap"], rated["variance"], m["five"], s.noise)
        if how == "no five":
            x = x[:, :1]
        if how == "cube":
            x = np.column_stack([x, x[:, 0] ** 3])
        if extra is not None:
            x = np.column_stack([x, extra])
    return backtest.walk_forward(m, x, models.PRACTICE_SEASONS, window)[0]


def starts(tour):
    """Totals that say how far to trust the source's start times, and whether it lists any match twice."""
    for name, seasons in (("2011-2022", models.PRACTICE_SEASONS), ("2023-2026", models.UNSEEN_SEASONS)):
        m = pd.concat([data.read(tour, s) for s in seasons], ignore_index=True)
        done = m[(m["status"] == "final") & (m["outcome"] == "completed")]
        at = pd.to_datetime(done["starts_at"].dropna(), utc=True)
        twice = done.assign(pair=[frozenset(p) for p in zip(done["a"], done["b"])]).duplicated(["event_id", "round", "pair"]).sum()
        days = (at.dt.tz_localize(None).dt.normalize() - pd.to_datetime(done.loc[at.index, "listed"])).dt.days
        print(f"{tour} {name}: {len(done):,} completed, {done['starts_at'].isna().mean():.1%} with no start. Of the rest, {(at.dt.minute % 30 == 0).mean():.1%} "
              f"start on the hour or half hour, {(at.dt.minute % 5 == 0).mean():.1%} on a multiple of five minutes, and {(at.dt.second != 0).mean():.1%} have seconds. "
              f"{twice} listed twice. Statuses: {m['status'].value_counts().to_dict()}. Days from the match date: {days.value_counts().to_dict()}")


def main(tour, *wanted):
    if wanted == ("starts",):
        return starts(tour)
    if len(wanted) == 1 and wanted[0] in tennis_followup.CHECKS:
        return tennis_followup.CHECKS[wanted[0]](tour)
    m, _ = prepare(tour)
    names = [n for n in ideas(models.SETTINGS[tour]) if not wanted or n.startswith(wanted)]
    with ProcessPoolExecutor() as pool:
        ours, *others = pool.map(attempt, [(tour, None), *((tour, n) for n in names)])
    table = m.assign(ours=ours)[ours.notna() & m["main"]]
    print(f"{tour}: {len(table):,} matches, log loss {log_loss(table['ours'], table['home_win']).mean():.5f}")
    for name, p in zip(names, others):
        t = table.assign(idea=p[table.index])
        cells = []
        for part in (t, t[t["season"].isin(LATE)]):
            found = compare(part, "idea", "ours")
            low, high = found["interval_95"]
            cells.append(f"{1000 * found['log_loss_gain']:+.2f} ({1000 * low:+.2f} to {1000 * high:+.2f})")
        better = sum(log_loss(g["idea"], g["home_win"]).mean() < log_loss(g["ours"], g["home_win"]).mean() for _, g in t.groupby("season"))
        print(f"| `{name}` | {ideas(models.SETTINGS[tour])[name][0]} | {' | '.join(cells)} | {better} of {t['season'].nunique()} |")


if __name__ == "__main__":
    main(*sys.argv[1:])
