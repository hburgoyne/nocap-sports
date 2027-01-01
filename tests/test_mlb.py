"""Checks that run on made-up games, so they need no downloads."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from jsonschema import Draft202012Validator

from nocap.catalog import current_season, find, load, season_name
from nocap.engine import record
from nocap.mlb import backtest, daily, models, predictor, uncertainty
from nocap.mlb.backtest import build_features
from nocap.mlb.ratings import Ratings

ROOT = Path(__file__).resolve().parents[1]
BEFORE = datetime(2027, 3, 1, tzinfo=timezone.utc)
START = "2027-04-01T19:10:00-07:00"


def predict(**change):
    request = {"home": "Dodgers", "away": "Giants", "starts_at": START, "now": BEFORE, "ratings": load(predictor.RATINGS)}
    return predictor.predict_game(**request | change)


@pytest.fixture
def games():
    """Six teams, three seasons, with a doubleheader every few days."""
    rng = np.random.default_rng(1)
    rows = []
    for season in (2001, 2002, 2003):
        for day in range(60):
            order = rng.permutation(6)
            pairs = [(order[0], order[1]), (order[2], order[3]), (order[4], order[5])]
            if day % 5 == 0:
                pairs.append(pairs[0])
            for home, away in pairs:
                row = {"date": season * 10000 + 401 + day % 30 + 100 * (day // 30), "season": season}
                for side, team in (("home", home), ("away", away)):
                    row |= {side: f"T{team}", f"{side}_starter": f"p{team}{rng.integers(3)}"}
                    line = dict(ab=34, h=8, d=2, t=0, hr=1, hbp=0, bb=3, k=8, outs=27)
                    row |= {f"{side}_{k}": int(v + rng.integers(0, 3)) for k, v in line.items()}
                row["home_win"] = int(rng.random() < 0.54)
                row |= {"home_runs": 3 + 2 * row["home_win"], "away_runs": 4}
                row["known_on"] = row["date"]
                rows.append(row)
    return pd.DataFrame(rows).sort_values("date", kind="stable").reset_index(drop=True)


def scramble(games, rows):
    """Replace every result in `rows` with something extreme."""
    changed = games.copy()
    changed.loc[rows, "home_win"] = 1 - changed.loc[rows, "home_win"]
    changed.loc[rows, "home_runs"] = 8 - changed.loc[rows, "home_runs"]
    for column in ("home_hr", "home_h", "away_k", "away_bb"):
        changed.loc[rows, column] += 9
    return changed


def test_no_future_information(games):
    """Changing results on or after a date must not change that date's features."""
    monthly, _ = build_features(games, wait="month")
    late, _ = build_features(scramble(games, games["date"] >= 20030501), wait="month")
    pd.testing.assert_frame_equal(monthly, late)  # held still since the start of the month
    for date in games["date"].unique()[[20, 75, 140]]:
        original, _ = build_features(games)
        changed, _ = build_features(scramble(games, games["date"] >= date))
        same = games["date"] <= date
        pd.testing.assert_frame_equal(original[same], changed[same])
        assert not np.allclose(original[~same], changed[~same])


def test_suspended_game_counts_only_once_finished(games):
    game = 30
    finished = games["date"].unique()[25]
    assert finished > games.loc[game, "date"]
    games.loc[game, "known_on"] = finished
    original, _ = build_features(games)
    changed, _ = build_features(scramble(games, games.index == game))
    unknown = games["date"] <= finished
    pd.testing.assert_frame_equal(original[unknown], changed[unknown])
    assert not np.allclose(original[~unknown], changed[~unknown])


def test_walk_forward_never_fits_on_the_season_it_predicts(games):
    features, _ = build_features(games)
    first = backtest.walk_forward(games, features, [2003])
    flipped = games.copy()
    later = flipped["season"] >= 2003
    flipped.loc[later, "home_win"] = 1 - flipped.loc[later, "home_win"]
    second = backtest.walk_forward(flipped, features, [2003])
    names = [*models.MODELS, models.ENSEMBLE]
    pd.testing.assert_frame_equal(first[names], second[names])


def test_fit_recovers_known_weights():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(200_000, 1))
    y = rng.random(len(x)) < models.predict([0.2, 0.7], x)
    assert models.fit(x, y) == pytest.approx([0.2, 0.7], abs=0.02)


def test_scores_match_hand_calculation():
    result = backtest.score([0.8, 0.4], [1, 0])
    assert result["log_loss"] == pytest.approx(-(np.log(0.8) + np.log(0.6)) / 2, abs=1e-5)
    assert result["brier"] == pytest.approx((0.04 + 0.16) / 2)


def test_ratings_survive_saving(games):
    _, ratings = build_features(games)
    loaded = Ratings.from_dict(json.loads(json.dumps(ratings.to_dict(keep_weight=0))))
    before = ratings.features("T0", "T1", "p00", "p11")
    assert loaded.features("T0", "T1", "p00", "p11") == pytest.approx(before, abs=1e-3)


@pytest.mark.parametrize("model", [*models.MODELS, models.ENSEMBLE])
def test_prediction_matches_the_shared_format(model):
    prediction = predict(home_starter="yamay001", model=model)
    schema = json.loads((ROOT / "public/schema/prediction.schema.json").read_text())
    Draft202012Validator(schema).validate(prediction)
    home, away = prediction["outcomes"]
    assert home["probability"] + away["probability"] == pytest.approx(1)
    assert home["range_80"][0] < home["probability"] < home["range_80"][1]
    assert away["range_80"] == pytest.approx([1 - x for x in reversed(home["range_80"])])


@pytest.mark.parametrize("name", ["LAN", "LAD", "lad", "Dodgers", "Los Angeles Dodgers", "LA Dodgers"])
def test_teams_go_by_many_names(name):
    assert predict(home=name)["outcomes"][0]["outcome"] == "LAN"


@pytest.mark.parametrize("name, team", [("A's", "ATH"), ("D-backs", "ARI"), ("NY Yankees", "NYA"), ("Philly", "PHI")])
def test_teams_go_by_short_names(name, team):
    assert predict(home=name)["outcomes"][0]["outcome"] == team


def test_a_full_name_beats_a_longer_one():
    pitchers = {"a": "Luis Castillo", "b": "Luis Felipe Castillo"}
    assert find("Luis Castillo", pitchers, "pitcher", "") == "a"
    with pytest.raises(ValueError, match="more than one"):
        find("Castillo", pitchers, "pitcher", "")


def test_every_abbreviation_is_a_real_team():
    assert set(predictor.ABBREVIATIONS.values()) <= set(predictor.TEAMS)


@pytest.mark.parametrize("name", ["yamay001", "Yamamoto", "yoshinobu yamamoto", "Yoshinobu Yamámoto"])
def test_pitchers_go_by_name_or_id(name):
    assert predict(home_starter=name)["inputs"]["home_starter"] == "Yoshinobu Yamamoto"


def test_range_depends_on_starters_and_date():
    def width(**change):
        low, high = predict(**change)["outcomes"][0]["range_80"]
        return models.logit(high) - models.logit(low)

    assert width(home_starter="yamay001", away_starter="Logan Webb") < width()
    assert width() < width(starts_at="2027-08-01T19:10:00-07:00")


def test_uncertainty_method_finds_a_known_error():
    """Invent leagues where our error is known, and check that the method recovers it."""
    rng = np.random.default_rng(0)
    seasons = range(2000, 2040)
    team_var, starter_var = 0.026, 0.016  # through July. The team part doubles in August
    parts = []
    for season in seasons:
        team = rng.normal(0, team_var**0.5, 30)
        starter = rng.normal(0, starter_var**0.5, (30, 5))
        for month, growth in ((6, 1), (8, 2)):
            home, away = np.array([rng.permutation(30) for _ in range(80)]).reshape(-1, 2).T
            h, a = rng.integers(5, size=(2, len(home)))
            gap = growth**0.5 * (team[home] - team[away]) + starter[home, h] - starter[away, a]
            parts.append(pd.DataFrame({
                "date": season * 10000 + month * 100 + 1, "season": season, "home": home, "away": away,
                "home_starter": home * 10 + h, "away_starter": away * 10 + a,
                "home_win": (rng.random(len(gap)) < models.expit(gap)).astype(int), "model": 0.5,
                "runs": gap + rng.normal(0, 2, len(gap)),
            }))
    league = pd.concat(parts, ignore_index=True)
    wins = uncertainty.shared_misses(league, uncertainty.win_misses(league, "model"))
    runs = uncertainty.shared_misses(league, league["runs"])
    found = uncertainty.variances(wins, runs, seasons)
    assert found["team_through_july"] == pytest.approx(team_var, abs=0.012)
    assert found["team_from_august"] == pytest.approx(2 * team_var, abs=0.016)
    assert found["starter"] == pytest.approx(starter_var, abs=0.011)

    test = uncertainty.coverage(league, "model", dict.fromkeys(seasons, found))
    assert test["inside_80_with_uncertainty"] == pytest.approx(0.8, abs=0.04)


def test_prediction_says_what_is_missing():
    missing = predict(home_starter="yamay001")["missing_inputs"]
    assert "away starting pitcher" in missing
    assert "home starting pitcher" not in missing


@pytest.mark.parametrize("change, warning", [
    ({}, "no schedule"),
    ({"starts_at": "2027-10-20T19:10:00-07:00"}, "postseason"),
    ({"model": "mlb-team-elo", "home_starter": "yamay001"}, "ignored"),
])
def test_warnings(change, warning):
    warnings = predict(**change)["warnings"]
    assert any(warning in found for found in warnings)


@pytest.mark.parametrize("change, message", [
    ({"home": "XXX"}, "No team"),
    ({"home": "New York"}, "more than one team"), ({"home": "LA"}, "more than one team"),
    ({"model": "nba-team-ratings"}, "not a baseball model"),
    ({"away": "LAD"}, "different teams"),
    ({"home_starter": "nobody"}, "leave him out"),
    ({"home_starter": "Lopez"}, "more than one starting pitcher"),
    ({"home_starter": "yamay001", "away_starter": "Yamamoto"}, "same pitcher"),
    ({"starts_at": "2027-04-01T19:10:00"}, "time zone"),
    ({"starts_at": "2026-04-01T19:10:00Z"}, "not started"),
    ({"starts_at": "2030-04-01T19:10:00Z"}, "too far"),
])
def test_bad_requests_say_what_is_wrong(change, message):
    with pytest.raises(ValueError, match=message):
        predict(**change)


# ---------- daily ratings ----------


def feed(number, day, home, away, score=None, kind="regular", state=None):
    """A game as BALLDONTLIE lists it."""
    runs = dict(zip(("home", "away"), score or (None, None)))
    return {
        "id": number, "date": f"2027-04-{day:02d}T23:10:00.000Z", "season_type": kind,
        "status_state": state or ("final" if score else "scheduled"),
        "home_team": {"abbreviation": home}, "away_team": {"abbreviation": away},
        **{f"{side}_team_data": {"runs": runs[side]} for side in runs},
    }


@pytest.fixture
def today(monkeypatch, tmp_path):
    """Ratings on the morning of April 10, 2027, in the format we publish."""
    monkeypatch.setattr(daily, "RAW", tmp_path)
    (tmp_path / "2027.json").write_text(json.dumps([
        feed(1, 8, "LAD", "SF", (9, 0)), feed(2, 9, "LAD", "SF", (4, 3)), feed(3, 9, "OAK", "NYY", (1, 2)),
        feed(4, 5, "SF", "LAD", (12, 0), kind="spring_training"), feed(5, 9, "CHC", "STL", state="postponed"),
        feed(6, 9, "UNK", "NYM", (5, 0)), feed(7, 11, "SF", "LAD"), feed(8, 12, "SF", "LAD"),
    ]))
    now = datetime(2027, 4, 10, 12, tzinfo=timezone.utc)
    listed = daily.read_schedule(2027)
    return now, listed, daily.current(load(predictor.RATINGS), listed, 2027, now)


def test_scores_move_teams_and_nothing_else_does(today):
    _, _, ratings = today
    start = Ratings.from_dict(load(predictor.RATINGS))
    start.start_season(2027)
    moved = {team for team in ratings["runs"] if abs(ratings["runs"][team] - start.runs[team]) > 1e-4}
    assert moved == {"LAN", "SFN", "ATH", "NYA"} and ratings["runs"]["LAN"] > start.runs["LAN"]
    assert ratings["starters"]["yamay001"] == pytest.approx(start.starters["yamay001"], abs=1e-3)
    assert ratings["results_through"] == "2027-04-09" and ratings["season"] == 2027


@pytest.mark.parametrize("score", [(None, 2), (None, None), (-1, 2)])
def test_a_final_without_a_score_changes_nothing(today, monkeypatch, tmp_path, capsys, score):
    now, _, before = today
    games = json.loads((tmp_path / "2027.json").read_text())
    (tmp_path / "2027.json").write_text(json.dumps([*games, feed(9, 9, "BOS", "NYY", score, state="final") | {"date": "2027-04-10T01:10:00.000Z"}]))
    after = daily.current(load(predictor.RATINGS), daily.read_schedule(2027), 2027, now)
    assert after["runs"] == before["runs"] and after["results_through"] == before["results_through"]
    assert "1 finished games have no usable score" in capsys.readouterr().out
    later = daily.current(load(predictor.RATINGS), daily.read_schedule(2027), 2027, now + timedelta(hours=12))
    assert later["missing_results"] == 1  # nothing newer has a result, so the source may be stuck


def test_runs_sent_as_text_count_the_same(today):
    now, listed, ratings = today
    as_text = listed.assign(**{side: [None if pd.isna(v) else str(int(v)) for v in listed[side]] for side in ("homePoints", "awayPoints")})
    assert daily.current(load(predictor.RATINGS), as_text, 2027, now) == ratings


def test_two_names_are_enough_in_season(today):
    now, _, ratings = today
    result = predictor.predict_game("Dodgers", "Giants", home_starter="Yamamoto", now=now, ratings=ratings)
    home, away = result["event"]["participants"]
    assert (home["id"], away["id"]) == ("SFN", "LAN") and result["event"]["starts_at"].startswith("2027-04-11")
    assert result["inputs"]["away_starter"] == "Yoshinobu Yamamoto" and result["inputs"]["on_schedule"]
    assert result["missing_inputs"] == ["injuries", "lineups", "home starting pitcher"] and not result["warnings"]
    second = predictor.predict_game("SF", "LAD", "2027-04-12T16:10:00-07:00", now=now, ratings=ratings)
    assert second["inputs"]["on_schedule"]
    made_up = predictor.predict_game("Cubs", "Mets", now=now, ratings=ratings)
    assert made_up["warnings"][0].startswith("Not a real game")


def test_uses_published_ratings_only_when_newer(today, monkeypatch):
    _, _, ratings = today
    monkeypatch.setattr(predictor.LEAGUE, "current_ratings", lambda: ratings)
    assert predictor.current_ratings()["season"] == 2027

    def missing():
        raise ValueError("not published")

    monkeypatch.setattr(predictor.LEAGUE, "current_ratings", missing)
    assert predictor.current_ratings()["season"] == 2026


def test_live_record_for_baseball(today):
    now, listed, ratings = today
    saved = record.predict_upcoming(listed, {predictor.DEFAULT: ratings}, models.BASELINE, now, estimate=predictor.estimate)
    assert set(saved["game_id"]) == {7} and set(saved["model"]) == {predictor.DEFAULT, models.BASELINE}
    assert saved["home_win_probability"].between(0.2, 0.8).all()


def test_an_empty_schedule_and_a_missed_winter_are_handled(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(daily, "RAW", tmp_path)
    (tmp_path / "2027.json").write_text("[]")
    daily.publish(tmp_path / "out", predictor.DEFAULT, 2027, BEFORE)
    assert "not out" in capsys.readouterr().out and not (tmp_path / "out").exists()
    with pytest.raises(ValueError, match="box scores first"):
        daily.current(load(predictor.RATINGS), daily.read_schedule(2027), 2028, BEFORE)


def test_a_baseball_season_is_one_year():
    assert current_season("mlb", datetime(2027, 9, 1)) == 2027 and season_name("mlb", 2027) == "2027"
