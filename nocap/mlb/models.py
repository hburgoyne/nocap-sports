"""Models that turn ratings into a home win probability.

Each model is a logistic regression on a few ratings, refitted before every
season on the seasons just before it.
"""

import numpy as np

from nocap.stats import expit, fit_logistic, logit

NAME = "MLB"
FIT_SEASONS = 10
OFF_SEASON = {1, 2, 11, 12}  # months with no games
CREDIT = (
    "Baseball scores during a season from BALLDONTLIE. Earlier seasons: the information used here was obtained free of "
    "charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at \"www.retrosheet.org\"."
)

MODELS = {
    "mlb-home-rate": [],
    "mlb-team-elo": ["elo_diff"],
    "mlb-runs-starters": ["run_diff", "starter_diff"],
}
BASELINE = "mlb-home-rate"
SETTINGS = ["mlb-runs-starters"]  # the models in the live record
ENSEMBLE = "mlb-ensemble"
ENSEMBLE_OF = ["mlb-team-elo", "mlb-runs-starters"]


def fit(features, wins):
    """Coefficients that minimize log loss. The first one is the intercept."""
    return fit_logistic(np.column_stack([np.ones(len(wins)), features]), wins)


def predict(coefficients, features):
    features = np.asarray(features, dtype=float)
    return expit(coefficients[0] + features @ np.asarray(coefficients[1:]))


def combine(probabilities):
    """Average on the log-odds scale."""
    return expit(np.mean([logit(p) for p in probabilities], axis=0))
