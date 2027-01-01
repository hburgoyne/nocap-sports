"""Temporary: choose settings on the practice seasons, one at a time, by log loss. Totals only."""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import run
from run import W
from nocap.cfb import data
from nocap.engine.ratings import Settings
from nocap.scoring import log_loss

START = Settings(noise=250, home=2.5, drift=0.1, keep=0.7, summer=20, newcomer=100, turnover=0, arrived=0, origin=0, back=0,
                 skill_back=0, skill_new=0, home_games=float("inf"))
GRID = {"keep": [.4, .5, .6, .7, .8, .9], "summer": [5, 10, 20, 30, 45, 60], "drift": [0, .03, .06, .1, .2, .4, .7], "noise": [180, 210, 230, 250, 280, 320],
        "home": [1.5, 2, 2.5, 3, 3.5], "newcomer": [50, 100, 200], "home_games": [30, 60, 120, 250, float("inf")], "window": [4, 6, 10, 20], "alone": [0, 1]}
PLAIN = None

def go(job):
    settings, window, alone = job
    W["conferences"] = {s: {t: (t if alone and "Independent" in str(c) else c) for t, c in cs.items()} for s, cs in PLAIN.items()}
    W["settings"] = settings
    rated = run.rate(settings)
    p = run.predict(rated, window)
    t = W["games"]["season"].isin(W["seasons"])
    return log_loss(p[t], W["games"].loc[t, "home_win"]).mean(), run.margin_loss(rated)[t].mean()

if __name__ == "__main__":
    seasons = range(2010, 2023)
    games, PLAIN, _ = data.load(range(data.FIRST_SEASON, 2023))
    W.update(league="cfb", data=data, seasons=seasons, window=10, games=games, conferences=PLAIN, rosters={})
    now, tried = {"settings": START, "window": 10, "alone": 0}, 0
    def variant(key, v):
        return {**now, key: v} if key in now else {**now, "settings": replace(now["settings"], **{key: v})}
    with Pool() as pool:
        best = pool.map(go, [tuple(now.values())])[0]
        t = games["season"].isin(seasons)
        print("start", best, int(t.sum()), "games. home", games.loc[t & (games.at_home == 1), "home_win"].mean(), flush=True)
        for sweep in range(3):
            before = best
            for key, values in GRID.items():
                options = [variant(key, v) for v in values]
                found = pool.map(go, [tuple(o.values()) for o in options], chunksize=1); tried += len(values)
                print(key, " ".join(f"{v}:{a:.5f}/{b:.4f}" for v, (a, b) in zip(values, found)), flush=True)
                i = min(range(len(found)), key=lambda i: found[i][0])
                if found[i][0] < best[0] - 2e-5:
                    now, best = options[i], found[i]
            print("sweep", sweep, best, now, flush=True)
            if best[0] > before[0] - 5e-5: break
    print("tried", tried)
