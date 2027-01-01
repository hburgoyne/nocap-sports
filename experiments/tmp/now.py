"""Temporary: 2026-27 so far, scored after the fact with the finished model. Totals only."""
import json
from nocap.cfb import data, models
from nocap.engine import backtest
from nocap.scoring import compare, score
S = models.SETTINGS["cfb-team-ratings"]
H = data.load(range(data.FIRST_SEASON, 2027)); g = H[0]
rated, _ = backtest.rate(*H, S)
r, w = backtest.walk_forward(g, rated, range(2023, 2027), S.noise, models.FIT_SEASONS)
r["base"] = backtest.baseline(g, models.FIT_SEASONS)[r.index]
n = r[r.season == 2026]
for name, t in (("2026", n), ("2026 postseason", n[n.postseason]), ("2023-25 postseason", r[r.postseason & (r.season < 2026)]), ("2023-25", r[r.season < 2026])):
    print("NOW", name, len(t), json.dumps(score(t["p"], t["home_win"])), "base", json.dumps(score(t["base"], t["home_win"])), json.dumps(compare(t, "p", "base")))
