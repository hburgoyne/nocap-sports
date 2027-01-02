"""Test our models for one league, or publish its ratings for today.

    python scripts/league.py cbb                      # test, then rewrite results and models
    python scripts/league.py cbb --ratings ratings/   # only write current ratings

Some leagues need a data key: see data.py. Raw data stays on this machine.
Baseball only publishes here. Its test is scripts/backtest.py.
"""

import argparse
import importlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from nocap.engine import backtest, schedule
from nocap.nba import injuries, predictor as nba
from nocap.catalog import MODELS_DIR, TENNIS, current_season, load, primary, runs_on, slug
from nocap.mlb import daily
from nocap.scoring import calibration, compare, score


def parts(league):
    """A league's data.py and models.py."""
    if league in TENNIS:
        import tennis  # here, because it uses this file's neighbors

        return tennis.parts(league)
    return tuple(importlib.import_module(f"nocap.{league}.{part}") for part in ("data", "models"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def iso(date):
    return f"{date // 10000}-{date // 100 % 100:02d}-{date % 100:02d}"


def publish_ratings(league, folder):
    """Today's ratings from each of our models, one file each."""
    now = datetime.now(timezone.utc)
    if league in TENNIS:
        import tennis

        return tennis.publish(league, folder, now)
    data, about = parts(league)
    if now.month in about.OFF_SEASON:
        return print("No games this month.")
    season = current_season(league, now)
    if league == "mlb":
        return daily.publish(folder, primary(league), season, now)
    history = games, _, _ = data.load(range(data.FIRST_SEASON, season + 1))
    listed = data.read_schedule(season)
    opening = None
    if not (games["season"] == season).any():  # no results yet, so last season's ratings are carried into this one
        opening = first_day(listed)
        if opening is None:
            return print("::warning::No game of this season has a date yet, so the last ratings stay.")
    names, through = schedule.teams(listed), iso(int(games["date"].max()))
    upcoming = schedule.upcoming(listed, now)
    facts = data.team_facts(season, now) if hasattr(data, "team_facts") else {}
    checks = {"missing_results": schedule.missing_results(listed, now),
              "old_inputs": data.old_inputs(season, now) if hasattr(data, "old_inputs") else {}}
    if league == "nba":
        checks["old_inputs"] |= nba_players_out(games, names, through, now)
    schedule.report(checks)
    folder.mkdir(exist_ok=True)
    digits = getattr(about, "DIGITS", 2)
    for model, settings in about.SETTINGS.items():
        if not runs_on(model, now.date()):
            continue
        _, ratings = backtest.rate(*history, settings)
        if opening:
            ratings.start_season(season, history[1][season], history[2].get(season, {}))
        (folder / f"{model}.json").write_text(json.dumps({
            "credit": about.CREDIT,
            "model": model,
            "season": season,
            "updated_at": now.isoformat(timespec="seconds"),
            "results_through": through,
            # The summer is already in the uncertainty, which grows again from the first game.
            **({"uncertain_from": opening} if opening else {}),
            **checks,
            "upcoming": upcoming,
            "teams": [{"id": slug(names[t]["name"]), **names[t], "rating": round(float(ratings.rating[i]), digits),
                       "home_edge": round(float(ratings.home_edge(t)), digits),
                       "last_played": day_iso(ratings.last_played.get(t)),
                       **(facts.get(t, {}) if settings.news else {})} for t, i in ratings.index.items()],
            # Row i holds the covariance of team i with teams 0 to i.
            "covariance": [[round(float(v), digits) for v in row[: i + 1]] for i, row in enumerate(ratings.spread)],
        }, separators=(",", ":")))
    print(f"Ratings for {len(names)} teams through {through}.")


def first_day(listed):
    """The day this season's first game is played, in Eastern time, or None if none is planned."""
    playing = listed[~listed["status"].isin(schedule.CALLED_OFF)]
    return iso(int(schedule.describe(playing, None)["date"].min())) if len(playing) else None


def nba_players_out(games, names, through, now):
    """Write down who is out of each team, in a file that we do not publish. Returns what is out of date.

    Without the list, predictions say that they do not know.
    """
    try:  # the last list, which counts how long each player has been out
        before = injuries.join(nba.LEAGUE.current_ratings(), injuries.read_current())
    except ValueError:
        before = {}
    rows, source = injuries.download(now, names)
    if rows is None:
        injuries.write_current(injuries.listing(None, None, now))
        return {"injury list": before.get("injuries_checked", "never")[:10]}
    players = load(MODELS_DIR / nba.LEAGUE.model / "players.json")
    found = injuries.team_facts(rows, players, games, names, before, now)
    print(f"{sum(p['sure'] for team in found.values() for p in team['out'])} regulars are out, by {source}.")
    injuries.write_current(injuries.listing({slug(names[t]["name"]): about["out"] for t, about in found.items()}, through, now))
    return {}


def day_iso(day):
    return None if day is None else str(np.datetime64("2000-01-01") + np.timedelta64(int(day), "D"))


def period(games):
    return {"start": iso(int(games["date"].min())), "end": iso(int(games["date"].max()))}


def card(league, name, games, tested, summary):
    _, about = parts(league)
    baseline = name == about.BASELINE
    fit_games = games[games["season"] > games["season"].max() - about.FIT_SEASONS]
    return {
        "schema_version": "0.1",
        "id": name,
        "version": about.VERSION,
        "author": {"name": "No Cap", "url": "https://github.com/hburgoyne/nocap-sports"},
        "summary": about.SUMMARIES[name],
        **about.GAME_CARD,
        "training_period": period(fit_games),
        "data_sources": about.DATA_SOURCES,
        "evaluation": {
            "method": "walk_forward",
            "test_period": period(tested),
            "sample_size": len(tested),
            "metric": "log_loss",
            "score": summary[name]["overall"]["log_loss"],
            "baseline": {"name": about.BASELINE, "score": summary[about.BASELINE]["overall"]["log_loss"]},
            "reproduce": f"python scripts/league.py {league}",
            "details": f"nocap/models/{league}-results.json",
        },
        "uncertainty": {
            "scale": "none measured: a comparison only" if baseline else
            "variance in points squared, for every pair of teams, in the daily ratings file",
        },
        "known_weaknesses": about.WEAKNESSES[name],
        **({} if baseline else {"experiments": f"https://raw.githubusercontent.com/hburgoyne/nocap-sports/main/experiments/{league}.md"}),
        "license": "MIT",
    }


def scores(tested, name, unseen_seasons):
    y, unseen = tested["home_win"], tested["season"].isin(unseen_seasons)
    return {
        "overall": score(tested[name], y),
        **({"unseen_seasons": {"seasons": [min(unseen_seasons), max(unseen_seasons)], "games": int(unseen.sum()),
                               **score(tested[name][unseen], y[unseen])}} if unseen.any() else {}),
        "by_season": {
            str(s): {"games": len(g), **score(g[name], g["home_win"])} for s, g in tested.groupby("season")
        },
        "by_month": {
            str(m): {"games": len(g), **score(g[name], g["home_win"])}
            for m, g in tested.groupby(tested["date"] // 100 % 100)
        },
        "postseason": score(tested[name][tested["postseason"]], y[tested["postseason"]]),
        "calibration": calibration(tested[name], y, edges=np.linspace(0, 1, 11)),
    }


def test(league):
    data, about = parts(league)
    default, baseline = primary(league), about.BASELINE
    test_seasons, unseen_seasons = about.TEST_SEASONS, about.UNSEEN_SEASONS
    history = games, _, _ = data.load(range(data.FIRST_SEASON, max(test_seasons) + 1))
    upcoming = max(test_seasons) + 1
    tested = games[games["season"].isin(test_seasons)].copy()
    tested[baseline] = backtest.baseline(games, about.FIT_SEASONS)[tested.index]
    details = {}
    for name, settings in about.SETTINGS.items():
        rated, _ = backtest.rate(*history, settings)
        results, weights = backtest.walk_forward(games, rated, [*test_seasons, upcoming], settings.noise, about.FIT_SEASONS)
        tested[name] = results["p"]
        details[name] = {
            "by_how_well_known": backtest.by_how_well_known(results, weights, settings.noise),
            "uncertainty_test": [
                backtest.coverage(*history, weights, settings, test_seasons, start) for start in (0, 70)
            ],
        }
        write(MODELS_DIR / name / "weights.json", {
            "home": round(float(weights[upcoming][0]), 5),
            "gap": round(float(weights[upcoming][1]), 5),
            "noise": settings.noise,
            **({"digits": 2} if hasattr(about, "DIGITS") else {}),
            "drift": settings.drift,
            **({"tired": settings.tired} if settings.tired else {}),
            **({"news": settings.news} if settings.news else {}),
            **({"bowls": about.BOWL_DOUBT} if hasattr(about, "BOWL_DOUBT") else {}),
        })
    write(MODELS_DIR / baseline / "weights.json", {"home_win_rate": round(float(backtest.home_rate(games, upcoming, about.FIT_SEASONS)), 5)})

    summary = {name: scores(tested, name, unseen_seasons) for name in (baseline, *about.SETTINGS)}
    unseen = tested[tested["season"].isin(unseen_seasons)]
    for name in about.SETTINGS:
        summary[name] |= {"comparisons": [compare(tested, name, baseline)], **details[name]}
    for other in about.SETTINGS:
        if other != default:
            summary[default]["comparisons"] += [
                compare(tested, default, other),
                {**compare(unseen, default, other), "seasons": [min(unseen_seasons), max(unseen_seasons)]},
            ]
    for name, entry in summary.items():
        print(name, entry["overall"], entry["unseen_seasons"], entry.get("comparisons"), entry.get("uncertainty_test"))

    write(MODELS_DIR / f"{league}-results.json", {
        "question": "Which team wins? Probability for the home team, set before the game.",
        "ratings": "Updated after every day of games, as published.",
        "test_seasons": [min(test_seasons), max(test_seasons)],
        "games": len(tested),
        "models": summary,
    })
    for name in summary:
        write(MODELS_DIR / name / "card.json", card(league, name, games, tested, summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("league", choices=["atp", "cbb", "cfb", "mlb", "nba", "nfl", "nhl", "wta"])
    parser.add_argument("--ratings", type=Path)
    args = parser.parse_args()
    if args.ratings:
        publish_ratings(args.league, args.ratings)
    elif args.league == "mlb":
        parser.error("The baseball test is scripts/backtest.py.")
    elif args.league in TENNIS:
        import tennis

        tennis.test(args.league)
    else:
        test(args.league)
