"""Scoring probabilities against results. Shared by every sport's test."""

import numpy as np
import pandas as pd


def log_loss(p, y):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def score(p, y):
    p, y = np.asarray(p), np.asarray(y)
    return {
        "log_loss": round(float(log_loss(p, y).mean()), 5),
        "brier": round(float(((p - y) ** 2).mean()), 5),
        "accuracy": round(float(((p > 0.5) == y).mean()), 4),
    }


FEWEST_DAYS = 10  # fewer than this say too little about how much days differ


def compare(results, model, other, draws=2000, seed=0):
    """How much lower `model`'s log loss is, with a 95% interval.

    Whole dates are resampled together, because games on one day are related.
    With too few dates there is no interval, because it would look far too sure.
    """
    y = results["home_win"]
    gain = log_loss(results[other], y) - log_loss(results[model], y)
    days = gain.groupby(results["date"]).agg(["sum", "count"]).to_numpy()
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(days), size=(draws, len(days)))
    samples = days[picks, 0].sum(axis=1) / days[picks, 1].sum(axis=1)
    low, high = np.percentile(samples, [2.5, 97.5])
    return {
        "versus": other,
        "log_loss_gain": round(float(gain.mean()), 5),
        "interval_95": [round(float(low), 5), round(float(high), 5)] if len(days) >= FEWEST_DAYS else None,
    }


def calibration(p, y, edges=(0, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 1)):
    """Average stated probability against how often the home team won."""
    frame = pd.DataFrame({"p": np.asarray(p), "y": np.asarray(y)})
    rows = []
    for band, part in frame.groupby(pd.cut(frame["p"], edges), observed=True):
        rows.append({
            "from": float(band.left), "to": float(band.right), "games": len(part),
            "predicted": round(float(part["p"].mean()), 4),
            "actual": round(float(part["y"].mean()), 4),
        })
    return rows
