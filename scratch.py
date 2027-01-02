import dataclasses as D, json, sys, time, itertools
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
from nocap.tennis import data
from nocap.tennis.ratings import Ratings, Settings
from nocap.scoring import log_loss
from nocap.stats import fit_logistic, expit
LAST = 2022
def load(t):
    f = pd.concat([data.read(t, s) for s in range(2007, LAST + 1)], ignore_index=True)
    f = f[(f.outcome == "completed") & (f.a_games + f.b_games > 0)].copy()
    f["day"] = (pd.to_datetime(f.date) - pd.Timestamp("2000-01-01")).dt.days
    f["share"] = 100 * (f.a_games - f.b_games) / (f.a_games + f.b_games)
    f["won"] = (f.a_sets > f.b_sets).astype(int)
    f["surface"] = f.surface.where(f.surface.notna(), None)
    return f.sort_values(["day", "id"], kind="stable").reset_index(drop=True)
DATA = {t: load(t) for t in data.TOURS}
def run(t, s):
    f = DATA[t]; r = Ratings(s); gaps = np.zeros(len(f)); var = np.zeros(len(f))
    z = (f.share + s.win * (2 * f.won - 1)).tolist(); rows = list(zip(f.day.tolist(), f.a.tolist(), f.b.tolist(), f.surface.tolist(), z, f.five.tolist()))
    i = 0
    while i < len(rows):
        j = i; d = rows[i][0]
        while j < len(rows) and rows[j][0] == d: 
            gaps[j], var[j] = r.compare(rows[j][1], rows[j][2], d, rows[j][3]); j += 1
        for q in rows[i:j]: r.update(q[1], q[2], d, q[3], q[4], q[5])
        i = j
    return gaps, var
def probs(t, s, gaps, var, window=5, seasons=range(2011, LAST + 1)):
    f = DATA[t]; x = gaps / np.sqrt(s.noise + var); X = np.column_stack([x, x * f.five]) if t == "atp" else x[:, None]
    p = np.full(len(f), np.nan)
    for y in seasons:
        past = f.season.between(y - window, y - 1).to_numpy() & f.main.to_numpy() & (f.season > 2007).to_numpy(); now = (f.season == y).to_numpy()
        w = fit_logistic(X[past], f.won[past]); p[now] = expit(X[now] @ w)
    return p, w
def loss(job):
    t, s, window = job; p, w = probs(t, s, *run(t, s), window); f = DATA[t]; k = ~np.isnan(p) & f.main
    return log_loss(p[k], f.won[k]).mean(), w.round(3).tolist()
STEPS = {"newcomer": (.6, .8, 1.25, 1.6), "start": (.4, .7, 1.3, 1.7), "drift": (.5, .75, 1.35, 2), "surface": (.5, .75, 1.35, 2), "surface_drift": (0, .4, 2.5), "win": (0, .5, .75, 1.35, 2), "noise": (.8, 1.25), "five": (.6, .8, 1.25)}
if __name__ == "__main__":
    t0 = time.time()
    with ProcessPoolExecutor() as pool:
        for t in data.TOURS:
            best = Settings(); b, w = loss((t, best, 5)); print(t, "n", int((DATA[t].main & (DATA[t].season >= 2011)).sum()), "first", round(b, 5), w, flush=True)
            one = time.time()
            for sweep in range(int(sys.argv[1]) if len(sys.argv) > 1 else 3):
                before = b
                for name, steps in STEPS.items():
                    if name == "five" and t == "wta": continue
                    tries = [D.replace(best, **{name: round(getattr(best, name) * k, 4)}) for k in steps]
                    for s, (l, w) in zip(tries, pool.map(loss, [(t, s, 5) for s in tries])):
                        if l < b: b, best = l, s
                print(t, "sweep", sweep, round(b, 5), best, round(time.time() - t0), flush=True)
                if before - b < 2e-5: break
