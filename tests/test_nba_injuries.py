"""NBA: our own list of who is out, from the source to a prediction and the live record."""

import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import injury_list  # noqa: E402
import league  # noqa: E402

from nocap.engine import record
from nocap.nba import data, injuries, predictor
from test_nba import NOW, PLAYERS, ask, chance, published

NAMES = {1: {"name": "Boston Celtics"}, 2: {"name": "Brooklyn Nets"}}
GAMES = pd.DataFrame({"date": [20261226, 20261227], "home": [1, 2], "away": [2, 1]})


def facts(*rows, before=None):
    return injuries.team_facts(rows, PLAYERS, GAMES, NAMES, before or {}, NOW)


def rated(*rows, checked=NOW, before=None):
    found, ratings = facts(*rows, before=before), published()
    by_id = {"boston-celtics": found[1], "brooklyn-nets": found[2]}
    teams = [{**team, **by_id.get(team["id"], {})} for team in ratings["teams"]]
    return {**ratings, "teams": teams, "injuries_checked": checked.isoformat()}


SOON = "2026-12-29T19:00:00-05:00"
STAR = ("Big Star", "boston-celtics", "out", "2027-01-05")


def test_our_list_is_used_unless_the_caller_gives_one():
    ours = ask(SOON, ratings=rated(STAR))
    assert ours["inputs"]["home_out"] == ["Big Star"] and ours["inputs"]["away_out"] == [] and not ours["missing_inputs"]
    assert ours["inputs"]["injuries_checked"] == "2026-12-28 12:00 UTC"
    assert chance(ours) == chance(ask(SOON, home_out=["Big Star"], away_out=[]))
    assert chance(ask(SOON, ratings=rated(STAR), home_out=[])) == chance(ask(SOON))
    assert ask(SOON, ratings=rated(STAR), away_out=["Other Star"])["inputs"]["home_out"] == ["Big Star"]


def test_a_player_counts_only_until_he_is_due_back():
    assert ask("2027-01-05T19:00:00-05:00", ratings=rated(STAR))["inputs"]["home_out"] == []
    today = ("Big Star", "boston-celtics", "out", "2026-12-28")  # due back today, but still out
    assert ask("2026-12-28T19:00:00-05:00", ratings=rated(today))["inputs"]["home_out"] == ["Big Star"]
    assert facts(("Big Star", "boston-celtics", "out", None))[1]["out"][0]["until"] == "2027-01-04"


def test_a_player_who_may_play_is_named_but_not_counted():
    result = ask(SOON, ratings=rated(("Big Star", "boston-celtics", "day-to-day", "2026-12-29")))
    assert result["inputs"]["home_out"] == [] and not result["warnings"][-1].startswith("Big Star")  # due back by then
    result = ask(SOON, ratings=rated(("Big Star", "boston-celtics", "questionable", "2026-12-30")))
    assert result["inputs"]["home_out"] == [] and "Big Star (Boston Celtics) may not play" in result["warnings"][-1]


def test_an_old_list_is_not_used():
    result = ask(SOON, ratings=rated(STAR, checked=NOW - timedelta(hours=41)))
    assert result["missing_inputs"] == ["home_out", "away_out"] and "injuries_checked" not in result["inputs"]


def test_leaves_out_who_changes_nothing():
    rows = [("End Bench", "boston-celtics", "out", None), ("Just Moved", "boston-celtics", "out", None), ("New Rookie", "boston-celtics", "out", None),
            ("Big Star", "boston-celtics", "probable", None), ("Big Star", "utah-jazz", "out", None)]
    assert facts(*rows)[1]["out"] == []
    assert ask(SOON, ratings=rated(("Long Gone", "boston-celtics", "out", None)))["inputs"]["home_out"] == []


def test_counts_games_missed_from_one_day_to_the_next():
    assert facts(STAR)[1]["out"][0]["missed"] == 0  # he played the last game our stats saw
    assert facts(("Long Gone", "boston-celtics", "out", None))[1]["out"][0]["missed"] == 21  # and one game since
    before = {"results_through": "2026-12-27", "injuries_checked": NOW.isoformat(),
              "teams": [{"id": "boston-celtics", "out": [{"name": "Big Star", "missed": 9}]}]}
    assert facts(STAR, before=before)[1]["out"][0]["missed"] == 9  # no new game
    later = pd.concat([GAMES, pd.DataFrame({"date": [20261228], "home": [1], "away": [2]})])
    found = injuries.team_facts([STAR], PLAYERS, later, NAMES, before, NOW)
    assert found[1]["out"][0]["missed"] == 10
    assert facts(("Long Gone", "boston-celtics", "out", None), before=before)[1]["out"][0]["missed"] == 0  # he came back, and is out again
    del before["injuries_checked"]  # the list failed yesterday, so nobody was counted
    assert facts(("Long Gone", "boston-celtics", "out", None), before=before)[1]["out"][0]["missed"] == 21


def test_the_record_keeps_both_versions():
    listed = pd.DataFrame([{
        "id": 7, "startDate": "2026-12-30T00:00:00Z", "status": "scheduled", "neutralSite": False,
        "homeTeam": "Boston Celtics", "awayTeam": "Brooklyn Nets", "homePoints": None, "awayPoints": None}])
    saved = record.predict_upcoming(listed, {"nba-team-ratings": rated(STAR)}, "nba-home-rate", NOW,
                                    estimate=predictor.estimate, plain="0.1.0")
    ours = saved[saved["model"] == "nba-team-ratings"].set_index("version")["home_win_probability"]
    assert len(ours) == 2 and ours.drop("0.1.0").iloc[0] < ours["0.1.0"]
    assert ours.drop("0.1.0").iloc[0] == pytest.approx(chance(ask(SOON, ratings=rated(STAR))), abs=0.001)
    final = listed.assign(status="final", homePoints=100, awayPoints=90)
    summary = record.summarize(saved, final, "nba-home-rate", datetime(2026, 12, 31, tzinfo=timezone.utc))
    assert summary["games_scored"] == 1 and [m["games"] for m in summary["models"] if m["model"] == "nba-team-ratings"] == [1, 1]


RULED_OUT = "Star (knee) has been ruled out for Monday's game."


def test_reads_the_source(monkeypatch, tmp_path):
    def row(status, back, description="Star (knee) is hurt."):
        return {"player": {"first_name": "Big", "last_name": "Star", "team_id": 1}, "status": status, "return_date": back, "description": description}

    rows = [row("Out", None), row("Day-To-Day", "2026-12-30", RULED_OUT), row("Day-To-Day", "2026-12-28", RULED_OUT), row("Day-To-Day", "2026-12-30")]
    monkeypatch.setattr(data, "RAW", tmp_path)
    monkeypatch.setattr(injuries.balldontlie, "fetch_all", lambda path: rows)
    found, source = injuries.download(NOW, NAMES)
    assert found[0] == ("Big Star", "boston-celtics", "out", None) and source == "BALLDONTLIE"
    assert [r[2] for r in found] == ["out", "out", "day-to-day", "day-to-day"]


def test_a_second_source_stands_in(monkeypatch, tmp_path):
    def fails(*_):
        raise OSError("secret detail")

    answer = {"date": "2026-12-28", "injuries": [{"name": "Big Star", "team": "BOS", "status": "Out", "return_date": None}]}
    monkeypatch.setattr(data, "RAW", tmp_path)
    monkeypatch.setattr(injuries.balldontlie, "fetch_all", fails)
    monkeypatch.setenv("DUNK_API_KEY", "key")
    monkeypatch.setattr(injuries.urllib.request, "urlopen", lambda *_, **__: io.StringIO(json.dumps({"data": answer})))
    names = {1: {"name": "Boston Celtics"}}
    assert injuries.download(NOW, names) == ([("Big Star", "boston-celtics", "out", None)], "DunkAPI")
    answer["date"] = "2026-12-20"
    assert injuries.download(NOW, names) == (None, None)


def test_a_third_source_stands_in(monkeypatch, tmp_path):
    def row(day, status):
        return {"athlete": {"displayName": "Big Star"}, "team": {"displayName": "Boston Celtics"}, "status": status, "date": f"{day}T20:00Z",
                "returnDate": "2026-12-30", "shortComment": RULED_OUT}

    answer = {"injuries": [row("2026-12-28", "Day-To-Day"), row("2026-12-20", "Out")]}
    monkeypatch.setattr(data, "RAW", tmp_path)
    monkeypatch.setattr(injuries, "SOURCES", {"third": injuries.from_realtime_sports})
    monkeypatch.setenv("REALTIMESPORTS_API_KEY", "key")
    monkeypatch.setattr(injuries.urllib.request, "urlopen", lambda *_, **__: io.StringIO(json.dumps({"data": answer})))
    assert injuries.download(NOW, NAMES) == ([("Big Star", "boston-celtics", "out", "2026-12-30")], "third")  # the newest record
    answer["injuries"].pop(0)
    assert injuries.download(NOW, NAMES) == (None, None)  # too old


def test_reads_lineups(monkeypatch, tmp_path):
    def side(team, status):
        return {"team": team, "lineup_status": status, "starters": [{"name": "Starter"}], "inactive": [{"name": "Sitter"}]}

    answer = {"games": [{"teams": [side("BOS", "Confirmed"), side("BKN", "Expected")]}]}
    monkeypatch.setattr(data, "RAW", tmp_path)
    monkeypatch.setenv("DUNK_API_KEY", "key")
    monkeypatch.setattr(injuries.urllib.request, "urlopen", lambda *_, **__: io.StringIO(json.dumps({"data": answer})))
    found = injuries.lineups(NOW.date(), NAMES)
    assert found == {"boston-celtics": (["Starter"], ["Sitter"]), "brooklyn-nets": ([], ["Sitter"])}


def test_the_live_server_joins_its_private_list(monkeypatch):
    listed = injuries.listing({"boston-celtics": facts(STAR)[1]["out"]}, "2026-12-27", NOW)
    asked = []

    def answer(request, timeout):
        asked.append(json.loads(request.data))
        if len(asked) == 2:
            raise OSError
        return io.BytesIO(json.dumps(listed).encode())

    clock = [1000.0]
    monkeypatch.setattr(injuries, "_saved", {"list": {}, "until": 0.0})
    monkeypatch.setattr(injuries.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(injuries.urllib.request, "urlopen", answer)
    monkeypatch.setattr(predictor.LEAGUE, "current_ratings", published)

    def live():
        return predictor.predict_game("Celtics", "Nets", SOON, now=NOW, players=PLAYERS)

    monkeypatch.delenv("NOCAP_LIVE_KEY", raising=False)
    assert live()["missing_inputs"] == ["home_out", "away_out"] and not asked  # anyone's own copy
    monkeypatch.setenv("NOCAP_LIVE_KEY", "secret")
    assert live()["inputs"]["home_out"] == ["Big Star"] and live()["inputs"]["away_out"] == []
    assert asked == [{"name": "nba-injuries", "key": "secret"}]
    clock[0] += 3601  # this time it fails, so the last list stays, and we wait a minute to ask again
    assert live()["inputs"]["home_out"] == live()["inputs"]["home_out"] == ["Big Star"] and len(asked) == 2
    clock[0] += 61
    assert live() and len(asked) == 3


def test_a_list_counts_from_its_own_day_not_from_the_ratings():
    listed = {"checked_at": NOW.isoformat(), "through": "2026-12-27", "out": {"boston-celtics": [{"name": "Big Star", "missed": 9}]}}
    before = injuries.join({**published(), "results_through": "2026-12-28"}, listed)
    later = pd.concat([GAMES, pd.DataFrame({"date": [20261228], "home": [1], "away": [2]})])
    assert injuries.team_facts([STAR], PLAYERS, later, NAMES, before, NOW)[1]["out"][0]["missed"] == 10
    assert injuries.join(published(), injuries.listing(None, None, NOW)) == published()  # no source answered


def test_the_daily_job_keeps_the_list_out_of_what_it_publishes(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "RAW", tmp_path)
    monkeypatch.setattr(league, "load", lambda path: PLAYERS)
    monkeypatch.setattr(predictor.LEAGUE, "current_ratings", published)
    monkeypatch.setattr(injuries, "download", lambda now, names: ([STAR], "test"))
    assert league.nba_players_out(GAMES, NAMES, "2026-12-27", NOW) == {}
    listed = injuries.read_current()
    assert [p["name"] for p in listed["out"]["boston-celtics"]] == ["Big Star"] and listed["through"] == "2026-12-27"
    monkeypatch.setattr(injuries, "download", lambda now, names: (None, None))
    assert league.nba_players_out(GAMES, NAMES, "2026-12-27", NOW) == {"injury list": "2026-12-28"}
    assert injuries.read_current() == {"checked_at": NOW.isoformat()}  # so the live server does not use yesterday's


def test_the_jobs_fetch_and_save_the_list(monkeypatch, tmp_path):
    saved, sent = [], []

    def ask(url, body, method="POST"):
        sent.append((url.split("/v1/")[1], body and json.loads(body)))
        return json.dumps(saved).encode()

    monkeypatch.setattr(data, "RAW", tmp_path)
    monkeypatch.setattr(injury_list.archive, "ask", ask)
    assert injury_list.fetch() == {} and injury_list.save() is None and len(sent) == 1  # nothing yet, so nothing to save
    saved.append({"content": injuries.listing({}, "2026-12-27", NOW)})
    assert injury_list.fetch() == injuries.read_current() == saved[0]["content"]
    injury_list.save()
    assert sent[-1] == ("rpc/save_live_input", {"name": "nba-injuries", "checked_at": NOW.isoformat(), "content": saved[0]["content"]})
