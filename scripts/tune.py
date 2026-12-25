"""Choose rating settings on 2005-2014, before the test seasons begin.

Changes one setting at a time and keeps whatever lowers log loss. Seasons from
2015 on are never loaded here, so they cannot influence the choice.

    python scripts/tune.py
"""

import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nocap.mlb import backtest, data, ratings  # noqa: E402

TUNING = range(2005, 2015)
OPTIONS = {
    "elo_k": ("mlb-team-elo", [2, 3, 4, 5, 6, 8]),
    "elo_keep": ("mlb-team-elo", [0.4, 0.5, 0.6, 0.7, 0.8]),
    "run_rate": ("mlb-runs-starters", [0.004, 0.006, 0.008, 0.01, 0.015, 0.02, 0.03]),
    "run_keep": ("mlb-runs-starters", [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]),
    "starter_decay": ("mlb-runs-starters", [0.95, 0.97, 0.98, 0.99, 1.0]),
    "starter_prior": ("mlb-runs-starters", [10, 20, 30, 45, 60, 90]),
    "starter_keep": ("mlb-runs-starters", [0.3, 0.4, 0.5, 0.6, 0.7, 0.85, 1.0]),
}


def main():
    games = data.load_games(range(1995, 2015))

    def loss(settings, model):
        features, _ = ratings.build_features(games, settings)
        results = backtest.walk_forward(games, features, TUNING)
        return backtest.score(results[model], results["home_win"])["log_loss"]

    best = ratings.Settings()
    for round_number in (1, 2):
        for name, (model, values) in OPTIONS.items():
            scores = {v: loss(replace(best, **{name: v}), model) for v in values}
            best = replace(best, **{name: min(scores, key=scores.get)})
            print(round_number, name, scores, flush=True)
    print(best)


if __name__ == "__main__":
    main()
