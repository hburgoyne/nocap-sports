"""Turn ratings into a win probability and its range."""

import numpy as np

from nocap.stats import expit


def features(at_home, gap, variance, noise):
    """Expected points from home court and from team quality, in units of a typical miss."""
    scale = np.sqrt(noise + variance)
    return np.column_stack([at_home / scale, gap / scale])


def probability(weights, at_home, gap, variance, noise):
    return expit(features(at_home, gap, variance, noise) @ np.asarray(weights))


def slope(weights, noise):
    """Log-odds per point of expected margin, for teams whose strength is known exactly."""
    return weights[1] / np.sqrt(noise)
