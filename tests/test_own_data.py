"""Running our models on someone else's file of games."""

import importlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import own_data  # noqa: E402

from nocap.catalog import current_season  # noqa: E402

NOW = datetime.now(timezone.utc)
TEAMS = ["Ash Elms", "Bay Owls", "Cedar Foxes", "Dune Rays", "Elk Jets", "Fern Bears"]


def invented(league):
    """Three seasons of invented games, where earlier teams in the list are better, and one game tomorrow."""
    rng, rows = np.random.default_rng(1), []
    for back in (2, 1, 0):
        first = NOW.replace(microsecond=0) - timedelta(days=365 * back + 130)
        for i in range(120):
            h, a = rng.choice(6, 2, replace=False)
            margin = round((a - h) * 3 + 2 + rng.normal(0, 8)) or 1
            rows.append([(first + timedelta(hours=25 * i)).isoformat(), TEAMS[h], TEAMS[a], 80 + max(margin, 0), 80 + max(-margin, 0)])
    rows.append([(NOW + timedelta(days=1)).isoformat(), TEAMS[0], TEAMS[5], "", ""])
    table = pd.DataFrame(rows, columns=own_data.NEEDED)
    return table.assign(home_conference="East", away_conference="East") if league in own_data.COLLEGE else table


@pytest.mark.parametrize("league", own_data.LEAGUES)
def test_a_file_becomes_a_prediction(league, tmp_path, capsys):
    invented(league).to_csv(tmp_path / "games.csv", index=False)
    own_data.main([league, str(tmp_path / "games.csv"), "--ratings", str(tmp_path / "mine.json")])
    said = capsys.readouterr().out
    assert "log loss" in said and "1 games not played yet" in said
    mine = json.loads((tmp_path / "mine.json").read_text())
    if mine["season"] != current_season(league, NOW + timedelta(days=1)):
        pytest.skip("tomorrow opens a new season")
    found = importlib.import_module(f"nocap.{league}.predictor").predict_game("Ash Elms", "Fern Bears", ratings=mine)
    assert found["inputs"]["on_schedule"]
    assert mine["teams"][[t["id"] for t in mine["teams"]].index("ash-elms")]["rating"] > 0


@pytest.mark.parametrize("change, problem", [
    ({"starts_at": "2026-01-05"}, "a zone"),
    ({"home_points": ""}, "both scores"),
    ({"away": "Ash Elms", "home": "Ash Elms"}, "play itself"),
    ({"neutral_site": "maybe"}, "neutral_site"),
    ({"starts_at": "2099-01-05T19:00:00Z"}, "future"),
])
def test_a_bad_row_is_named(change, problem, tmp_path):
    table = invented("nba").astype(str).assign(neutral_site="false")
    table.loc[3, list(change)] = list(change.values())
    table.to_csv(tmp_path / "games.csv", index=False)
    with pytest.raises(ValueError, match=f"(?s){problem}.*Lines: 5"):
        own_data.read(tmp_path / "games.csv", "nba")


def test_matches_what_the_ratings_learn_from(tmp_path):
    """The same games give the same table as a league's own reader: shots count in hockey, and only there."""
    table = invented("nhl").assign(home_shots=30, away_shots=20)
    table.to_csv(tmp_path / "games.csv", index=False)
    games = own_data.history(own_data.read(tmp_path / "games.csv", "nhl"), "nhl")[0]
    assert np.allclose(games["learn"], 0.6 * games["margin"] + 0.4 * 0.09 * 10)
