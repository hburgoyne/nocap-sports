"""Models that turn ratings into a home win probability.

Each model is a logistic regression on a few ratings, refitted before every
season on the seasons just before it.
"""

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

FIT_SEASONS = 10

MODELS = {
    "mlb-home-rate": [],
    "mlb-team-elo": ["elo_diff"],
    "mlb-runs-starters": ["run_diff", "starter_diff"],
}
ENSEMBLE = "mlb-ensemble"
ENSEMBLE_OF = ["mlb-team-elo", "mlb-runs-starters"]


def fit(features, wins):
    """Coefficients that minimize log loss. The first one is the intercept."""
    x = np.column_stack([np.ones(len(wins)), features])
    y = np.asarray(wins, dtype=float)

    def loss(w):
        z = x @ w
        return np.mean(np.logaddexp(0, z) - y * z), x.T @ (expit(z) - y) / len(y)

    return minimize(loss, np.zeros(x.shape[1]), jac=True, method="BFGS").x


def predict(coefficients, features):
    features = np.asarray(features, dtype=float)
    return expit(coefficients[0] + features @ np.asarray(coefficients[1:]))


def combine(probabilities):
    """Average on the log-odds scale."""
    return expit(np.mean([logit(p) for p in probabilities], axis=0))
