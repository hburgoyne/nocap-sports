"""Walk-forward testing: fit on past seasons, predict the next one, repeat."""

import heapq

import pandas as pd

from nocap.mlb import models
from nocap.mlb.ratings import Ratings, Settings
from nocap.scoring import calibration, compare, score

KEEP = ["date", "season", "home", "away", "home_starter", "away_starter", "home_win"]


def build_features(games, settings=Settings(), daily=True):
    """Features for every game, using only results known before that date.

    Results are held until the date has passed. That covers both games of a
    doubleheader, and suspended games that finish weeks later. With daily=False,
    ratings stay as they were when the last season ended.
    """
    ratings = Ratings(settings)
    waiting, rows = [], []
    for i, row in enumerate(games.to_dict("records")):
        cutoff = row["date"] if daily else row["season"] * 10000
        while waiting and waiting[0][0] < cutoff:
            ratings.update(heapq.heappop(waiting)[2])
        ratings.start_season(row["season"])
        rows.append(
            ratings.features(row["home"], row["away"], row["home_starter"], row["away_starter"])
        )
        heapq.heappush(waiting, (row["known_on"], i, row))
    while waiting:
        ratings.update(heapq.heappop(waiting)[2])
    return pd.DataFrame(rows, index=games.index), ratings


def walk_forward(games, daily, seasons, used=None):
    """One row per game with each model's probability for the home team.

    Models are always fitted on `daily` features. `used` can replace the features
    they predict from.
    """
    used = daily if used is None else used
    parts = []
    for season in seasons:
        past = games["season"].between(season - models.FIT_SEASONS, season - 1)
        now = games["season"] == season
        part = games.loc[now, KEEP].copy()
        for name, columns in models.MODELS.items():
            weights = models.fit(daily.loc[past, columns], games.loc[past, "home_win"])
            part[name] = models.predict(weights, used.loc[now, columns])
        part[models.ENSEMBLE] = models.combine([part[m] for m in models.ENSEMBLE_OF])
        parts.append(part)
    return pd.concat(parts)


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
