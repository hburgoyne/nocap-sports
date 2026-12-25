"""Probability math shared by every sport."""

import numpy as np

Z80 = 1.2816  # standard deviations on each side of an 80% range


def expit(x):
    return 1 / (1 + np.exp(-x))


def logit(p):
    return np.log(p / (1 - p))


def range80(p, variance):
    """An 80% range around p, given the variance of our error on the log-odds scale."""
    reach = Z80 * np.sqrt(variance)
    return expit(logit(p) - reach), expit(logit(p) + reach)


def fit_logistic(x, y):
    """Coefficients that minimize log loss, one for each column of x."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    weights = np.zeros(x.shape[1])
    for _ in range(10):  # Newton's method, which settles in about five steps here
        p = expit(x @ weights)
        weights += np.linalg.solve((x.T * p * (1 - p)) @ x, x.T @ (y - p))
    return weights
