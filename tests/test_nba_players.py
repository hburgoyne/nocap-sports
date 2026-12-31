"""The NBA player experiment: who counts as playing, and nothing learned early."""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import nba_players  # noqa: E402

from nocap.nba import data, players  # noqa: E402

STAR, STEADY, OTHER = 1, 2, 3


@pytest.fixture
def games(monkeypatch, tmp_path):
    """Team 10 plays team 20 four times. Its star misses the third game."""
    monkeypatch.setattr(data, "RAW", tmp_path)

    def row(game, team, player, points):
        return {**dict.fromkeys(players.COUNTS), "game": game, "team": team, "player": player, "min": "30:00", "pts": points}

    rows = []
    for game in (1, 2, 3, 4):
        rows += [row(game, 10, STEADY, 10), row(game, 20, OTHER, 10)] + [row(game, 10, STAR, 40)] * (game != 3)
    (tmp_path / "2010-stats.json").write_text(json.dumps(rows))
    return pd.DataFrame({"id": [1, 2, 3, 4], "season": 2010, "day": [1, 2, 3, 4], "home": 10, "away": 20})


def test_a_missing_star_costs_points_only_once_it_is_known(games):
    hindsight = nba_players.news(games, who="played")["home_news"].tolist()
    assert hindsight[0] == 0  # nobody has a history yet
    assert hindsight[2] < hindsight[1] < hindsight[3]
    last = nba_players.news(games, who=1)["home_news"].tolist()
    assert last[2] > last[1] and last[3] < last[2]  # notices a game late, both ways


def test_a_game_does_not_change_its_own_news(games):
    before = nba_players.news(games, who=1)
    path = data.RAW / "2010-stats.json"
    path.write_text(json.dumps([r if r["game"] != 4 else r | {"pts": 1} for r in json.loads(path.read_text())]))
    # The first season has no earlier one to set the league average, so only the scale may move.
    after = nba_players.news(games, who=1)
    assert (before["home_news"] > before["away_news"]).tolist() == (after["home_news"] > after["away_news"]).tolist()


def test_minutes():
    assert [players.minutes(m) for m in ("35", "21:30", "", None)] == [35, 21.5, 0, 0]


def test_a_long_absence_stops_counting(games):
    out = nba_players.absences(games)
    assert out["home_news"].tolist()[:2] == [0, 0] and out["home_news"][2] < 0 == out["home_news"][3]
    assert (nba_players.absences(games, within=0)["home_news"] == 0).all()
    assert nba_players.absences(games, back=1)["home_news"][3] > 0  # he is back


def test_the_published_table(games):
    row = {r["name"]: r for r in players.table(games.head(3), {STAR: "A Star", STEADY: "B Steady"}, {10: "ten", 20: "twenty"})}
    assert row["A Star"]["points"] > row["B Steady"]["points"] and row["A Star"]["team"] == "ten"
    assert row["A Star"]["missed"] == 1 and row["B Steady"]["missed"] == 0  # he sat out the third game
