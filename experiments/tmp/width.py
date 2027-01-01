"""Temporary: how many practice win totals the ranges hold, by width. Practice seasons only."""
from dataclasses import replace
from multiprocessing import Pool
import numpy as np
from nocap.cfb import data, models
from nocap.engine import backtest
S = models.SETTINGS["cfb-team-ratings"]; P = models.PRACTICE_SEASONS
H = data.load(range(data.FIRST_SEASON, max(P) + 1))
def go(k):
    s = replace(S, noise=S.noise * k, drift=S.drift * k, summer=S.summer * k, newcomer=S.newcomer * k)
    rated, _ = backtest.rate(*H, s)
    r, w = backtest.walk_forward(H[0], rated, P, s.noise, models.FIT_SEASONS)
    c = [backtest.coverage(*H, w, s, P, d) for d in (0, 35, 70)]
    return k, [(x["win_totals"], x["inside_80_luck_only"], x["inside_80_with_uncertainty"]) for x in c], backtest.by_how_well_known(r, w, s.noise)
if __name__ == "__main__":
    with Pool() as pool:
        for k, c, known in pool.imap(go, (1, .8, .6, .5)): print("WIDTH", k, c, round(float(np.mean([x[2] for x in c])), 4), flush=True); k == 1 and print("KNOWN", known)
