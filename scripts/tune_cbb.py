"""Choose college rating settings on 2008-2015, before the test seasons begin.

Changes one setting at a time and keeps whatever best predicts margins. Later
seasons are never loaded here. Needs CBBD_API_KEY. Takes about 10 minutes.

    python scripts/tune_cbb.py
"""

from dataclasses import replace

import numpy as np
from backtest_cbb import load

from nocap.cbb import backtest, data
from nocap.cbb.ratings import Settings

OPTIONS = {
    "summer": [8, 12, 15, 20],
    "drift": [0.01, 0.02, 0.04, 0.08],
    "keep": [0.6, 0.7, 0.8, 0.9],
    "continuity": [0, 6, 9, 12],
    "noise": [95, 100, 105, 110],
    "newcomer": [20, 40, 80],
    "home": [3.25, 3.5, 3.75],
}


def main():
    games, conferences, returning = load(range(data.FIRST_SEASON, 2016))
    scored = games["season"] >= 2008

    def loss(settings):
        """Average negative log likelihood of each margin."""
        rated, _ = backtest.rate(games, conferences, returning, settings)
        variance = settings.noise + rated["variance"]
        miss = games["margin"] - settings.home * games["at_home"] - rated["gap"]
        return float((np.log(variance) + miss**2 / variance)[scored].mean() / 2)

    best = Settings()
    for round_number in (1, 2):
        for name, values in OPTIONS.items():
            scores = {v: loss(replace(best, **{name: v})) for v in values}
            best = replace(best, **{name: min(scores, key=scores.get)})
            print(round_number, name, scores, flush=True)
    print(best)


if __name__ == "__main__":
    main()
