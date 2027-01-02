import subprocess, sys; sys.path.insert(0, "scripts")
import pandas as pd
from nocap.tennis import backtest, data, models
from ranges import line
def go(t):
    m = data.load(t, range(data.FIRST_SEASON, 2023)); s = models.SETTINGS[t]
    r, _ = backtest.rate(m, s); x = backtest.features(r.gap, r.variance, m.five, s.noise)
    p, w = backtest.walk_forward(m, x, range(2011, 2023), 5)
    e = backtest.shared_error(m, s, w, range(2011, 2023)); print(t, w[2022])
    line("All", e)
    for n, part in e.groupby(pd.qcut(e.variance, 3, labels=["best", "mid", "least"]), observed=True): line(n, part)
ps = [subprocess.Popen([sys.executable, "experiments/tennis.py", t]) for t in data.TOURS]
for t in data.TOURS: go(t)
[p.wait() for p in ps]
