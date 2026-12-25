"""Models that turn ratings into a home win probability.

Each model is a logistic regression on a few ratings, refitted before every
season on the seasons just before it.
"""

import numpy as np

FIT_SEASONS = 10

MODELS = {
    "mlb-home-rate": [],
    "mlb-team-elo": ["elo_diff"],
    "mlb-runs-starters": ["run_diff", "starter_diff"],
}
ENSEMBLE = "mlb-ensemble"
ENSEMBLE_OF = ["mlb-team-elo", "mlb-runs-starters"]


def expit(x):
    return 1 / (1 + np.exp(-x))


def logit(p):
    return np.log(p / (1 - p))


def fit(features, wins):
    """Coefficients that minimize log loss. The first one is the intercept."""
    x = np.column_stack([np.ones(len(wins)), features])
    y = np.asarray(wins, dtype=float)
    weights = np.zeros(x.shape[1])
    for _ in range(10):  # Newton's method, which settles in about five steps here
        p = expit(x @ weights)
        weights += np.linalg.solve((x.T * p * (1 - p)) @ x, x.T @ (y - p))
    return weights


def predict(coefficients, features):
    features = np.asarray(features, dtype=float)
    return expit(coefficients[0] + features @ np.asarray(coefficients[1:]))


def combine(probabilities):
    """Average on the log-odds scale."""
    return expit(np.mean([logit(p) for p in probabilities], axis=0))
