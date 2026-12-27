"""Test the college basketball model on 2016-2026, or publish today's ratings.

Needs CBBD_API_KEY. Raw data stays on this machine.

    python scripts/backtest_cbb.py            # test, then rewrite results and models
    python scripts/backtest_cbb.py --ratings ratings.json   # only write current ratings
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from nocap.catalog import MODELS_DIR, slug
from nocap.cbb import backtest, data
from nocap.cbb.ratings import Settings
from nocap.scoring import calibration, compare, score

TEST_SEASONS = range(2016, 2027)
VERSION = "0.1.0"
DEFAULT = "cbb-team-ratings"
GAME_CARD = {
    "sport": "basketball",
    "league": "NCAA Division I men",
    "question_types": ["winner"],
    "inputs": [
        {"name": "home", "description": "Home team name, or either team at a neutral site", "required": True},
        {"name": "away", "description": "Away team name", "required": True},
        {"name": "neutral_site", "description": "True if neither team is at home", "required": False},
    ],
}
DATA_SOURCES = [{
    "name": "CollegeBasketballData.com game results, rosters, and player minutes",
    "license": "Allows published models and predictions, but not republishing the data. See docs/data-sources.md.",
    "url": "https://collegebasketballdata.com/",
}]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def iso(date):
    return f"{date // 10000}-{date // 100 % 100:02d}-{date % 100:02d}"


def load(seasons):
    games = data.load_games(seasons)
    conferences = {
        s: {team: about["conference"] for team, about in data.read_teams(s).items()} for s in seasons
    }
    returning = {s: data.returning(s, conferences[s]) for s in seasons[1:]}
    return games, conferences, returning


def publish_ratings(path):
    season = data.current_season(datetime.now(timezone.utc))
    games, conferences, returning = load(range(data.FIRST_SEASON, season + 1))
    _, ratings = backtest.rate(games, conferences, returning)
    if ratings.season != season:
        raise SystemExit("No games have been played this season yet.")
    names = data.read_teams(season)
    path.write_text(json.dumps({
        "credit": "Data provided by CollegeBasketballData.com.",
        "season": season,
        "results_through": iso(int(games["date"].max())),
        "teams": [{"id": slug(names[t]["name"]), **names[t], "rating": round(float(ratings.rating[i]), 2)}
                  for t, i in ratings.index.items()],
        # Row i holds the covariance of team i with teams 0 to i.
        "covariance": [[round(float(v), 2) for v in row[: i + 1]] for i, row in enumerate(ratings.spread)],
    }, separators=(",", ":")))
    print(f"Ratings for {len(names)} teams through {iso(int(games['date'].max()))}.")


def period(games):
    return {"start": iso(int(games["date"].min())), "end": iso(int(games["date"].max()))}


def card(name, games, tested, summary):
    fit_games = games[games["season"] > games["season"].max() - backtest.FIT_SEASONS]
    baseline = name != DEFAULT
    return {
        "schema_version": "0.1",
        "id": name,
        "version": VERSION,
        "author": {"name": "No Cap", "url": "https://github.com/hburgoyne/nocap-sports"},
        "summary": (
            "Gives every home team the recent home win rate, and 50% at neutral sites. The baseline to beat."
            if baseline else
            "Rates every Division I team in points from scores, updated daily, and tracks how well each pair of teams can be compared."
        ),
        **GAME_CARD,
        "training_period": period(fit_games),
        "data_sources": DATA_SOURCES,
        "evaluation": {
            "method": "walk_forward",
            "test_period": period(tested),
            "sample_size": len(tested),
            "metric": "log_loss",
            "score": summary[name]["overall"]["log_loss"],
            "baseline": {"name": "cbb-home-rate", "score": summary["cbb-home-rate"]["overall"]["log_loss"]},
            "reproduce": "python scripts/backtest_cbb.py",
            "details": "nocap/models/cbb-results.json",
        },
        "uncertainty": {
            "scale": "none measured: a comparison only" if baseline else
            "variance in points squared, for every pair of teams, in the daily ratings file",
        },
        "known_weaknesses": ["Ignores which teams are playing. Use it only as a comparison."] if baseline else [
            "Does not know about injuries, suspensions, lineups, travel, or rest.",
            "Gives every home team the same home advantage.",
            "Early in the season it leans on last year's rating and on how much of the roster returned. It does not know how good new players are.",
            "Rosters are as the source lists them today, which may include players who joined or left during a season.",
            "Covers games between two Division I teams only.",
        ],
        "license": "MIT",
    }


def scores(tested, name):
    y = tested["home_win"]
    return {
        "overall": score(tested[name], y),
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


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ratings", type=Path)
    args = parser.parse_args()
    if args.ratings:
        return publish_ratings(args.ratings)

    settings = Settings()
    games, conferences, returning = load(range(data.FIRST_SEASON, max(TEST_SEASONS) + 1))
    rated, _ = backtest.rate(games, conferences, returning, settings)
    upcoming = max(TEST_SEASONS) + 1
    tested, weights = backtest.walk_forward(games, rated, TEST_SEASONS, settings.noise)
    _, latest = backtest.walk_forward(games, rated, [upcoming], settings.noise)

    summary = {name: scores(tested, name) for name in backtest.MODELS}
    summary[DEFAULT]["comparisons"] = [compare(tested, DEFAULT, "cbb-home-rate")]
    summary[DEFAULT]["by_how_well_known"] = backtest.by_how_well_known(tested, weights, settings.noise)
    summary[DEFAULT]["uncertainty_test"] = [
        backtest.coverage(games, conferences, returning, weights, settings, TEST_SEASONS, start)
        for start in (0, 70)
    ]
    for name, entry in summary.items():
        print(name, entry["overall"])

    write(MODELS_DIR / "cbb-results.json", {
        "question": "Which team wins? Probability for the home team, set before the game.",
        "ratings": "Updated after every day of games, as published.",
        "test_seasons": [min(TEST_SEASONS), max(TEST_SEASONS)],
        "games": len(tested),
        "models": summary,
    })
    write(MODELS_DIR / DEFAULT / "weights.json", {
        "home": round(float(latest[upcoming][0]), 5),
        "gap": round(float(latest[upcoming][1]), 5),
        "noise": settings.noise,
        "drift": settings.drift,
    })
    recent = games[(games["season"] > upcoming - 1 - backtest.FIT_SEASONS) & (games["at_home"] == 1)]
    write(MODELS_DIR / "cbb-home-rate" / "weights.json", {"home_win_rate": round(float(recent["home_win"].mean()), 5)})
    for name in summary:
        write(MODELS_DIR / name / "card.json", card(name, games, tested, summary))


if __name__ == "__main__":
    main()
