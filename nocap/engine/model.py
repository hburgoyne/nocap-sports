"""Turn ratings into a win probability and its range."""

import math

import numpy as np

from nocap.stats import Z80, expit, range80

NORMAL_RANGES = {"cbb", "cfb"}  # leagues whose results follow the normal curve, which nears certainty sooner. See docs/team-ranges.md
NORMAL = 1.68  # log-odds for each typical miss: the weight that fits results whose luck is normal
bell = np.vectorize(lambda z: 0.5 * math.erfc(-z / 2**0.5), otypes=[float])


def features(at_home, gap, variance, noise):
    """Expected points from home court and from team quality, in units of a typical miss."""
    scale = np.sqrt(noise + variance)
    return np.column_stack([at_home / scale, gap / scale])


def probability(weights, at_home, gap, variance, noise):
    return expit(features(at_home, gap, variance, noise) @ np.asarray(weights))


def slope(weights, noise):
    """Log-odds per point of expected margin, for teams whose strength is known exactly."""
    return weights[1] / np.sqrt(noise)


def range_around(league, p, weights, at_home, gap, variance, noise):
    """The 80% range of a probability, from the variance of our error about the gap."""
    steep = slope(weights, noise)
    if league not in NORMAL_RANGES:
        return range80(p, variance * steep**2)
    middle, reach = steep * gap + at_home * weights[0] / np.sqrt(noise), Z80 * np.sqrt(variance) * steep
    # The probability stays on the logistic curve, so for a near-certain favorite it can fall just outside. Then the range stretches to hold it.
    return np.minimum(bell((middle - reach) / NORMAL), p), np.maximum(bell((middle + reach) / NORMAL), p)
