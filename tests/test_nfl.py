"""NFL: reading the source, news about players, and predictions."""

import json
import urllib.error
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from nocap.catalog import current_season, slug
from nocap.engine import backtest
from nocap.nfl import data
from nocap.nfl.models import SETTINGS
from nocap.nfl.players import Players
from nocap.nfl.predictor import predict_game

NOW = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)
SUNDAY = "2027-01-03T13:00:00-05:00"


def published(**changes):
    def team(name, quarterbacks, **more):
        starter = next(iter(quarterbacks))
        return {"id": slug(name), "name": name, "rating": 0, "news": quarterbacks[starter], "quarterback": starter,
                "quarterbacks": quarterbacks, "missing_points": 0, "missing": [], "injury_report": True, **more}

    names = ["Kansas City Chiefs", "Buffalo Bills", "New York Giants", "New York Jets", "Washington Commanders"]
    return {
        "model": "nfl-injury-ratings", "season": 2026, "results_through": "2026-12-27",
        "teams": [team(n, {"Pat Star": 4.0, "Bo Backup": -3.0}, **(changes if i == 0 else {})) for i, n in enumerate(names)],
        "covariance": [[8.0 if i == j else 0.0 for j in range(i + 1)] for i in range(len(names))],
    }


def predict(home="Chiefs", away="Bills", ratings=None, **more):
    return predict_game(home, away, SUNDAY, now=NOW, ratings=ratings or published(), **more)


def chance(result):
    return result["outcomes"][0]["probability"]


@pytest.mark.parametrize("asked, team", [("KC", "kansas-city-chiefs"), ("Commanders", "washington-commanders"),
                                         ("NYG", "new-york-giants"), ("NY Jets", "new-york-jets"), ("wsh", "washington-commanders")])
def test_team_names(asked, team):
    result = predict(asked)
    assert result["event"]["participants"][0]["id"] == team and result["event"]["league"] == "NFL"


def test_a_backup_quarterback_lowers_the_chance():
    usual, backup = predict(), predict(home_quarterback="backup")
    assert chance(backup) < chance(usual) and backup["details"]["player_news_points"] == -7
    assert usual["inputs"]["home_quarterback"] == "Pat Star" and backup["inputs"]["home_quarterback"] == "Bo Backup"
    assert chance(predict(away_quarterback="Bo Backup")) > chance(usual)
    with pytest.raises(ValueError, match="Pat Star, Bo Backup"):
        predict(home_quarterback="Somebody Else")


def test_missing_players_still_count_with_another_quarterback():
    hurt = published(news=2.0, missing_points=-2.0, missing=["Big Tackle"])
    assert chance(predict(ratings=hurt)) < chance(predict())
    result = predict(ratings=hurt, home_quarterback="Bo Backup")
    assert result["details"]["player_news_points"] == -9 and result["inputs"]["home_missing"] == ["Big Tackle"]


def test_says_when_the_injury_report_is_not_out():
    result = predict(ratings=published(injury_report=False))
    assert result["missing_inputs"] == ["home_injury_report"] and "injury report" in result["warnings"][-1]
    assert not predict()["missing_inputs"]


def test_seasons_are_named_for_their_start():
    assert current_season("nfl", datetime(2027, 1, 3)) == 2026 and current_season("nba", datetime(2027, 1, 3)) == 2027
    with pytest.raises(ValueError, match="2026-27 season"):
        predict_game("Chiefs", "Bills", "2027-09-12T13:00:00-04:00", now=NOW, ratings=published())


# ---------- history ----------

QUARTERBACK = ["player_id", "position", "week", "team", "attempts", "sacks_suffered", "carries", "passing_epa", "rushing_epa"]


@pytest.fixture
def season():
    """Three weeks of one matchup. Team A's star tackle is ruled out in week 3."""
    tables = {
        "stats": (QUARTERBACK, [[q, "QB", w, t, 40, 0, 0, epa, 0] for w in (1, 2, 3)
                                for q, t, epa in (("good", "A", 20.0), ("bad", "B", -20.0))]),
        "rosters": (["week", "team", "gsis_id", "pfr_id", "status"], [[1, "A", "tackle", "TackA", "ACT"]]),
        "snaps": (["week", "team", "player", "pfr_player_id", "position", "offense_pct", "defense_pct"],
                  [[w, "A", "Big Tackle", "TackA", "T", 1.0, 0.0] for w in (1, 2)]),
        "injuries": (["week", "team", "gsis_id", "report_status"], [[3, "A", "tackle", "Out"], [2, "A", "tackle", "Questionable"]]),
    }
    def table(name, seasons, columns):
        found = pd.DataFrame(tables[name][1], columns=tables[name][0]).assign(season=2020)
        return pd.concat([found, found.head(1).assign(season=2019)]) if name == "stats" else found

    games = pd.DataFrame({"season": 2020, "week": [1, 2, 3], "day": [0, 7, 14], "home": "A", "away": "B", "at_home": 1,
                          "margin": 7, "homeQuarterbackId": "good", "awayQuarterbackId": "bad"})
    return table, tables, games


def test_news_uses_only_what_came_before(season):
    table, tables, games = season
    news = Players(table, [2020]).history(games)
    assert news.loc[0, "home_news"] == news.loc[0, "away_news"] == pytest.approx(30 * -0.08)  # nobody is known yet
    assert news.loc[1, "home_news"] > news.loc[0, "home_news"] and news.loc[1, "away_news"] < news.loc[0, "away_news"]
    whole = Players(table, [2020], missing=0).history(games)
    assert news.loc[2, "home_news"] == pytest.approx(whole.loc[2, "home_news"] - 0.5)  # the tackle, who played every snap
    assert news.loc[1, "home_news"] == whole.loc[1, "home_news"]  # questionable is not out

    tables["stats"][1][4][7] = 400  # what happens in week 3 must not change any news before it
    assert Players(table, [2020]).history(games).equals(news)


def test_a_team_keeps_its_reserve_list_in_its_week_off(season):
    table, tables, games = season
    tables["injuries"][1].clear()
    tables["rosters"][1].extend([[2, "A", "tackle", "TackA", "RES"], [3, "B", "bad", "QbB", "ACT"]])
    players = Players(table, [2020])
    players.history(games.iloc[:2])
    assert players.today("A", 2020, 3, {})["missing"] == ["Big Tackle"]
    tables["rosters"][1].append([3, "A", "tackle", "TackA", "ACT"])  # his team's next list has him back
    players = Players(table, [2020])
    players.history(games.iloc[:2])
    assert players.today("A", 2020, 3, {})["missing"] == []


def test_ratings_learn_without_the_news(season):
    _, _, games = season
    news = games.assign(home_news=7.0, away_news=0.0)
    leagues, settings = {2020: {"A": "NFL", "B": "NFL"}}, SETTINGS["nfl-injury-ratings"]
    with_news, _ = backtest.rate(news, leagues, {}, settings)
    plain, _ = backtest.rate(games.assign(margin=0), leagues, {}, SETTINGS["nfl-team-ratings"])
    assert with_news.loc[0, "gap"] == 7 and plain.loc[0, "gap"] == 0
    assert with_news.loc[2, "gap"] < 7  # seven points were already explained, so the home edge counts against them


def test_reads_the_source(monkeypatch, tmp_path):
    rows = [
        ["a", 2026, 1, "REG", "2026-09-13", "13:00", "OAK", "BUF", 20, 17, 3, "Home"],
        ["b", 2026, 2, "REG", "2026-09-20", "13:00", "BUF", "KC", 20, 20, 0, "Home"],
        ["c", 2026, 3, "REG", "2026-09-27", "09:30", "KC", "NYG", 10, 24, -14, "Neutral"],
        ["d", 2026, 17, "REG", "2027-01-03", None, "KC", "BUF", None, None, None, "Home"],
    ]
    columns = ["game_id", "season", "week", "game_type", "gameday", "gametime", "home_team", "away_team",
               "home_score", "away_score", "result", "location"]
    pd.DataFrame(rows, columns=columns).assign(home_qb_id="x", away_qb_id="y").to_csv(tmp_path / "games.csv", index=False)
    monkeypatch.setattr(data, "RAW", tmp_path)
    games, leagues, _ = data.results([2026])
    assert games[["home", "week", "at_home", "margin"]].values.tolist() == [["LV", 1, 1, 3], ["KC", 3, 0, -14]]  # no tie
    assert set(leagues[2026]) == {"LV", "BUF", "KC", "NYG"}
    listed = data.read_schedule(2026)
    assert listed["startTimeTbd"].tolist() == [False, False, False, True]
    assert listed["startDate"].iloc[0] == "2026-09-13T17:00:00Z" and listed["status"].iloc[3] == "scheduled"


def test_one_failed_download_does_not_stop_the_others(monkeypatch, tmp_path):
    def fetch(source, path):
        if "injuries_2026" in source:
            raise urllib.error.HTTPError(source, 404, "gone", {}, None)
        if "games" in source:
            raise TimeoutError
        path.write_text("ok")

    monkeypatch.setattr(data, "RAW", tmp_path)
    monkeypatch.setattr(data, "_fetch", fetch)
    monkeypatch.setattr(data.time, "sleep", lambda seconds: None)
    assert sorted(data.download(2026)) == ["games.csv", "injuries-2026.csv"]
    assert (tmp_path / "depth-2026.csv").exists() and (tmp_path / "injuries-2025.csv").exists()


def test_names_inputs_that_are_behind(monkeypatch, tmp_path):
    listed = pd.DataFrame({"startDate": ["2026-12-20T18:00:00Z", "2026-12-27T18:00:00Z"], "week": [15, 16], "homeTeamId": ["BUF", "KC"], "awayTeamId": ["LA", "NE"]})
    monkeypatch.setattr(data, "read_schedule", lambda season: listed)
    monkeypatch.setattr(data, "RAW", tmp_path)
    monkeypatch.setattr(data, "COPIES", tmp_path / "copies.json")
    for name in data.FILES:
        pd.DataFrame({"week": [15, 16, 15], "team": ["KC", "KC", "BUF"]}).to_csv(tmp_path / f"{name}-2026.csv")
    pd.DataFrame({"dt": ["2026-12-27T12:00:00Z"]}).to_csv(tmp_path / "depth-2026.csv")
    assert data.old_inputs(2026, NOW) == {"reserve list of the Los Angeles Rams": "before this season"}  # Buffalo had week 16 off
    pd.DataFrame({"week": [16, 15, 16], "team": ["KC", "BUF", "LA"]}).to_csv(tmp_path / "rosters-2026.csv")
    assert data.old_inputs(2026, NOW) == {}

    pd.DataFrame({"week": [14]}).to_csv(tmp_path / "injuries-2026.csv")
    data.COPIES.write_text(json.dumps({"snaps-2026.csv": "2026-12-26T09:00:00+00:00", "snaps-2019.csv": "2026-12-26T09:00:00+00:00"}))
    assert data.old_inputs(2026, NOW) == {"snap counts": "2026-12-26", "injury reports": "in week 14"}
    assert "depth charts" in data.old_inputs(2026, NOW + timedelta(days=8))


def test_predictions_name_old_inputs():
    ratings = published() | {"updated_at": NOW.isoformat(), "missing_results": 0, "old_inputs": {"injury reports": "2026-12-26"}}
    assert "injury reports (last updated 2026-12-26)" in predict(ratings=ratings)["warnings"][0]
    assert "last updated" not in str(predict(ratings=ratings | {"old_inputs": {}})["warnings"])


def test_this_weeks_injuries_do_not_reach_later_games():
    hurt = published(news=2.0, missing_points=-2.0, missing=["Big Tackle"], next_game="2027-01-03", later={
        "news": 4.0, "quarterback": "Pat Star", "missing_points": 0, "missing": []})
    now, later = predict(ratings=hurt), predict_game("Chiefs", "Bills", "2027-01-10T13:00:00-05:00", now=NOW, ratings=hurt)
    assert now["inputs"]["home_missing"] == ["Big Tackle"] and not now["missing_inputs"]
    assert later["inputs"]["home_missing"] == [] and later["missing_inputs"] == ["home_injury_report"]
    assert chance(later) > chance(now) and "not the next game" in later["warnings"][-1]


def test_an_unavailable_quarterback_is_named():
    out = published(quarterback="Bo Backup", news=-3.0, quarterbacks_out=["Pat Star"])
    assert predict(ratings=out)["inputs"]["home_missing"] == ["Pat Star"]
    chosen = predict(ratings=out, home_quarterback="Pat Star")
    assert "Pat Star was out" in chosen["warnings"][-1] and chosen["inputs"]["home_missing"] == []
