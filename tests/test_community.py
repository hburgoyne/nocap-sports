"""Contributed models: the guide's example works, and no model sees a result early."""

import re
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from nocap.cbb import community

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "add-a-model.md"


def example():
    module = types.ModuleType("example")
    exec(re.search(r"```python\n(.*?)```", GUIDE.read_text(), re.S)[1], module.__dict__)
    return module


def league(seasons=(2010, 2011, 2012), teams=30):
    rng, rows = np.random.default_rng(0), []
    skill = rng.normal(0, 8, teams)
    for season in seasons:
        for day in range(50):
            for home, away in rng.permutation(teams).reshape(-1, 2)[:8]:
                margin = round(skill[home] - skill[away] + 3 + rng.normal(0, 10)) or 1
                rows.append((season * 1000 + day, season * 365 + day, season, home, away, "A", "A", 1, False, 70 + margin, 70))
    games = pd.DataFrame(rows, columns=community.RESULT)
    return games, {s: dict.fromkeys(range(teams), "A") for s in seasons}, {}


MODELS = [example()] + [community.module(name) for name in community.names()]


@pytest.mark.parametrize("module", MODELS, ids=lambda m: m.__name__)
def test_model_follows_the_rules_and_learns(module):
    history = games, _, _ = league()
    answers = community.replay(module.Model(), *history, seasons=[2012])
    tested = games.loc[list(answers)]
    assert set(answers) == set(games.index[games["season"] == 2012])
    p, won = np.array([a[0] for a in answers.values()]), tested["home_points"] > tested["away_points"]
    assert ((p > 0.5) == won).mean() > 0.6
    assert {"version", "author", "summary", "range", "known_weaknesses"} <= set(module.ABOUT)


def test_model_never_sees_a_result_before_predicting():
    class Spy:
        def __init__(self):
            self.waiting = None

        def start_season(self, season, teams):
            assert teams[0] == {"conference": "A", "returning": None}

        def predict(self, games):
            assert not {"home_points", "away_points", "margin", "home_win"} & set(games.columns)
            self.waiting = list(games.index)
            return [(0.5, 0.4, 0.6)] * len(games)

        def learn(self, games):
            assert list(games.index) == self.waiting

    history = league((2010,))
    assert len(community.replay(Spy(), *history, seasons=[2010])) == len(history[0])


@pytest.mark.parametrize("answer", [(1.2, 0.4, 1.3), (0.5, 0.6, 0.7), (float("nan"), 0.1, 0.9), (0.5, 0.0, 0.9)])
def test_unsound_predictions_are_refused(answer):
    with pytest.raises(ValueError, match="Expected 0 <"):
        community.checked([answer], pd.DataFrame({"home": [1]}))


def test_missing_predictions_are_refused():
    with pytest.raises(ValueError, match="Expected 2"):
        community.checked([(0.5, 0.4, 0.6)], pd.DataFrame({"home": [1, 2]}))
