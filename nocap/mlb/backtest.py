"""Walk-forward testing: fit on past seasons, predict the next one, repeat."""

import heapq
from copy import deepcopy

import pandas as pd

from nocap.mlb import models
from nocap.mlb.ratings import Ratings, Settings
from nocap.mlb.uncertainty import period
from nocap.scoring import calibration, compare, score

KEEP = ["date", "season", "home", "away", "home_starter", "away_starter", "home_win"]


def build_features(games, settings=Settings(), learn="scores", wait="day"):
    """Features for every game, using only results known before that date.

    learn: what moves the ratings during a season. "scores" is what the published
    ratings do: final scores move teams, and box scores wait for the season to end.
    "box" uses box scores every day, and None changes nothing until the season ends.
    wait: with "month", results are held until the next month begins.

    Results are held until the date has passed. That covers both games of a
    doubleheader, and suspended games that finish weeks later.
    """
    full, live, season = Ratings(settings), None, None  # `full` moves once a year
    waiting, played, rows = [], [], []
    move = {"scores": Ratings.update_score, "box": Ratings.update, None: lambda *_: None}[learn]
    for i, row in enumerate(games.to_dict("records")):
        if row["season"] != season:
            _finish(full, played)
            season, waiting, played = row["season"], [], []
            full.start_season(season)
            live = deepcopy(full)
        cutoff = row["date"] if wait == "day" else period(row["date"]) * 100 + season * 10000
        while waiting and waiting[0][0] < cutoff:
            move(live, heapq.heappop(waiting)[2])
        rows.append(live.features(row["home"], row["away"], row["home_starter"], row["away_starter"]))
        heapq.heappush(waiting, (row["known_on"], i, row))
        played.append((row["known_on"], i, row))
    _finish(full, played)
    return pd.DataFrame(rows, index=games.index), full


def _finish(ratings, played):
    for _, _, row in sorted(played, key=lambda x: x[:2]):
        ratings.update(row)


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
