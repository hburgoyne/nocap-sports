"""Walk-forward testing: fit on past seasons, predict the next one, repeat."""

import heapq

import numpy as np
import pandas as pd

from nocap.mlb import models
from nocap.mlb.ratings import Ratings, Settings


def build_features(games, settings=Settings()):
    """Features for every game, using only results known before that date.

    Results are held until the date has passed. That covers both games of a
    doubleheader, and suspended games that finish weeks later.
    """
    ratings = Ratings(settings)
    waiting, rows = [], []
    for i, row in enumerate(games.to_dict("records")):
        while waiting and waiting[0][0] < row["date"]:
            ratings.update(heapq.heappop(waiting)[2])
        ratings.start_season(row["season"])
        rows.append(
            ratings.features(row["home"], row["away"], row["home_starter"], row["away_starter"])
        )
        heapq.heappush(waiting, (row["known_on"], i, row))
    while waiting:
        ratings.update(heapq.heappop(waiting)[2])
    return pd.DataFrame(rows, index=games.index), ratings


def log_loss(p, y):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def walk_forward(games, features, seasons):
    """One row per game with each model's probability for the home team."""
    parts = []
    for season in seasons:
        past = games["season"].between(season - models.FIT_SEASONS, season - 1)
        now = games["season"] == season
        part = games.loc[now, ["date", "season", "home", "away", "home_win"]].copy()
        for name, columns in models.MODELS.items():
            weights = models.fit(features.loc[past, columns], games.loc[past, "home_win"])
            part[name] = models.predict(weights, features.loc[now, columns])
        part[models.ENSEMBLE] = models.combine([part[m] for m in models.ENSEMBLE_OF])
        parts.append(part)
    return pd.concat(parts)


def score(p, y):
    p, y = np.asarray(p), np.asarray(y)
    return {
        "log_loss": round(float(log_loss(p, y).mean()), 5),
        "brier": round(float(((p - y) ** 2).mean()), 5),
        "accuracy": round(float(((p > 0.5) == y).mean()), 4),
    }


def compare(results, model, other, draws=2000, seed=0):
    """How much lower `model`'s log loss is, with a 95% interval.

    Whole dates are resampled together, because games on one day are related.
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
        "interval_95": [round(float(low), 5), round(float(high), 5)],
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


def summarize(results):
    names = [*models.MODELS, models.ENSEMBLE]
    y = results["home_win"]
    summary = {}
    for name in names:
        entry = {
            "overall": score(results[name], y),
            "by_season": {
                str(season): {"games": len(part), **score(part[name], part["home_win"])}
                for season, part in results.groupby("season")
            },
            "calibration": calibration(results[name], y),
        }
        entry["comparisons"] = [compare(results, name, o) for o in names if o != name]
        summary[name] = entry
    return summary
