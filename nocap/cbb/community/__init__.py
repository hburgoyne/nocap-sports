"""Contributed college basketball models, one file each. See docs/add-a-model.md.

A model never sees a result before it predicts the game. It is given one day at
a time: first the games without scores, then the same games with them.
"""

import importlib
import pkgutil

from nocap.basketball import schedule
from nocap.catalog import MODELS_DIR, load

KNOWN = ["date", "day", "season", "home", "away", "home_conference", "away_conference", "at_home", "postseason"]
RESULT = [*KNOWN, "home_points", "away_points"]


def names():
    """The file name of every contributed model."""
    return sorted(module.name for module in pkgutil.iter_modules(__path__))


def model_id(name):
    return "cbb-" + name.replace("_", "-")


def card(name):
    """The model's card, or None if it has not been tested yet."""
    path = MODELS_DIR / model_id(name) / "card.json"
    return load(path) if path.exists() else None


def module(name):
    return importlib.import_module(f"{__name__}.{name}")


def checked(predictions, games):
    """The model's answers as (p, low, high). Refuses anything that is not a sound probability."""
    answers = [tuple(float(x) for x in answer) for answer in predictions]
    if len(answers) != len(games):
        raise ValueError(f"Expected {len(games)} predictions and got {len(answers)}.")
    for p, low, high in answers:
        if not 0 < low <= p <= high < 1:
            raise ValueError(f"Expected 0 < low <= p <= high < 1 and got p={p}, low={low}, high={high}.")
    return answers


def replay(model, games, conferences, rosters, seasons=()):
    """Show a model every game in order. Returns its predictions for `seasons`, by row of `games`."""
    answers, current = {}, None
    for (season, _), today in games.groupby(["season", "day"], sort=True):
        if season != current:
            model.start_season(season, _teams(season, conferences, rosters))
            current = season
        if season in seasons:
            answers |= zip(today.index, checked(model.predict(today[KNOWN].copy()), today))
        model.learn(today[RESULT].copy())
    return answers


def upcoming(name, season, games, conferences, rosters):
    """A function that predicts scheduled games, using every result so far."""

    def predict(scheduled):
        model = module(name).Model()
        replay(model, games, conferences, rosters)
        if games["season"].max() != season:
            model.start_season(season, _teams(season, conferences, rosters))
        return checked(model.predict(schedule.describe(scheduled, season)[KNOWN]), scheduled)

    return predict


def _teams(season, conferences, rosters):
    known = rosters.get(season, {})
    return {
        team: {"conference": conference, "returning": known[team]["back"] if team in known else None}
        for team, conference in conferences[season].items()
    }
