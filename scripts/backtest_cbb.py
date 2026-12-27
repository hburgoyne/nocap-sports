"""Test the college basketball model on 2016-2026, or publish today's ratings.

Needs CBBD_API_KEY. Raw data stays on this machine.

    python scripts/backtest_cbb.py            # test, then rewrite results and models
    python scripts/backtest_cbb.py --ratings ratings/   # only write current ratings
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from nocap.catalog import MODELS_DIR, runs_on, slug
from nocap.cbb import backtest, data
from nocap.cbb.predictor import DEFAULT
from nocap.cbb.ratings import SETTINGS
from nocap.scoring import calibration, compare, score

TEST_SEASONS = range(2016, 2027)
UNSEEN_SEASONS = range(2024, 2027)  # never used to choose anything. See docs/evaluation.md.
VERSION = "0.1.0"
BASELINE = "cbb-home-rate"
SUMMARIES = {
    "cbb-roster-ratings": "Rates every Division I team in points from scores, updated daily. Starts each season from who came back, who arrived, and how good they were.",
    "cbb-team-ratings": "Our first ratings model. Knows how much of each roster came back, but nothing about new players.",
    BASELINE: "Gives every home team the recent home win rate, and 50% at neutral sites. The baseline to beat.",
}
LIMITS = [
    "Does not know about injuries, suspensions, lineups, travel, or rest.",
    "Rosters are as the source lists them today, which may include players who joined or left during a season.",
    "Covers games between two Division I teams only.",
]
WEAKNESSES = {
    "cbb-roster-ratings": ["Does not rate players with no college minutes last season, such as freshmen.", *LIMITS],
    "cbb-team-ratings": ["Counts every new player as unknown, including transfers.", "Gives every home team the same home advantage.", *LIMITS],
    BASELINE: ["Ignores which teams are playing. Use it only as a comparison."],
}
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
    rosters = {s: data.rosters(s, conferences[s]) for s in seasons[1:]}
    return games, conferences, rosters


def publish_ratings(folder):
    """Today's ratings from each of our models, one file each."""
    now = datetime.now(timezone.utc)
    season = data.current_season(now)
    history = games, _, _ = load(range(data.FIRST_SEASON, season + 1))
    names, through = data.read_teams(season), iso(int(games["date"].max()))
    upcoming = data.upcoming(season, now)
    folder.mkdir(exist_ok=True)
    for model, settings in SETTINGS.items():
        if not runs_on(model, now.date()):
            continue
        _, ratings = backtest.rate(*history, settings)
        if ratings.season != season:
            raise SystemExit("No games have been played this season yet.")
        (folder / f"{model}.json").write_text(json.dumps({
            "credit": "Data provided by CollegeBasketballData.com.",
            "model": model,
            "season": season,
            "updated_at": now.isoformat(timespec="seconds"),
            "results_through": through,
            "upcoming": upcoming,
            "teams": [{"id": slug(names[t]["name"]), **names[t], "rating": round(float(ratings.rating[i]), 2),
                       "home_edge": round(float(ratings.home_edge(t)), 2)} for t, i in ratings.index.items()],
            # Row i holds the covariance of team i with teams 0 to i.
            "covariance": [[round(float(v), 2) for v in row[: i + 1]] for i, row in enumerate(ratings.spread)],
        }, separators=(",", ":")))
    print(f"Ratings for {len(names)} teams through {through}.")


def period(games):
    return {"start": iso(int(games["date"].min())), "end": iso(int(games["date"].max()))}


def card(name, games, tested, summary):
    fit_games = games[games["season"] > games["season"].max() - backtest.FIT_SEASONS]
    return {
        "schema_version": "0.1",
        "id": name,
        "version": VERSION,
        "author": {"name": "No Cap", "url": "https://github.com/hburgoyne/nocap-sports"},
        "summary": SUMMARIES[name],
        **GAME_CARD,
        "training_period": period(fit_games),
        "data_sources": DATA_SOURCES,
        "evaluation": {
            "method": "walk_forward",
            "test_period": period(tested),
            "sample_size": len(tested),
            "metric": "log_loss",
            "score": summary[name]["overall"]["log_loss"],
            "baseline": {"name": BASELINE, "score": summary[BASELINE]["overall"]["log_loss"]},
            "reproduce": "python scripts/backtest_cbb.py",
            "details": "nocap/models/cbb-results.json",
        },
        "uncertainty": {
            "scale": "none measured: a comparison only" if name == BASELINE else
            "variance in points squared, for every pair of teams, in the daily ratings file",
        },
        "known_weaknesses": WEAKNESSES[name],
        **({} if name == BASELINE else {"experiments": "https://raw.githubusercontent.com/hburgoyne/nocap-sports/main/experiments/cbb.md"}),
        "license": "MIT",
    }


def scores(tested, name):
    y, unseen = tested["home_win"], tested["season"].isin(UNSEEN_SEASONS)
    return {
        "overall": score(tested[name], y),
        **({"unseen_seasons": {"seasons": [min(UNSEEN_SEASONS), max(UNSEEN_SEASONS)], "games": int(unseen.sum()),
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


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ratings", type=Path)
    args = parser.parse_args()
    if args.ratings:
        return publish_ratings(args.ratings)

    history = games, _, _ = load(range(data.FIRST_SEASON, max(TEST_SEASONS) + 1))
    upcoming = max(TEST_SEASONS) + 1
    tested = games[games["season"].isin(TEST_SEASONS)].copy()
    tested[BASELINE] = backtest.baseline(games)[tested.index]
    details = {}
    for name, settings in SETTINGS.items():
        rated, _ = backtest.rate(*history, settings)
        results, weights = backtest.walk_forward(games, rated, [*TEST_SEASONS, upcoming], settings.noise)
        tested[name] = results["p"]
        details[name] = {
            "by_how_well_known": backtest.by_how_well_known(results, weights, settings.noise),
            "uncertainty_test": [
                backtest.coverage(*history, weights, settings, TEST_SEASONS, start) for start in (0, 70)
            ],
        }
        write(MODELS_DIR / name / "weights.json", {
            "home": round(float(weights[upcoming][0]), 5),
            "gap": round(float(weights[upcoming][1]), 5),
            "noise": settings.noise,
            "drift": settings.drift,
        })
    write(MODELS_DIR / BASELINE / "weights.json", {"home_win_rate": round(float(backtest.home_rate(games, upcoming)), 5)})

    summary = {name: scores(tested, name) for name in (BASELINE, *SETTINGS)}
    unseen = tested[tested["season"].isin(UNSEEN_SEASONS)]
    for name in SETTINGS:
        summary[name] |= {"comparisons": [compare(tested, name, BASELINE)], **details[name]}
    summary[DEFAULT]["comparisons"] += [
        compare(tested, DEFAULT, "cbb-team-ratings"),
        {**compare(unseen, DEFAULT, "cbb-team-ratings"), "seasons": [min(UNSEEN_SEASONS), max(UNSEEN_SEASONS)]},
    ]
    for name, entry in summary.items():
        print(name, entry["overall"], entry["unseen_seasons"], entry.get("comparisons"), entry.get("uncertainty_test"))

    write(MODELS_DIR / "cbb-results.json", {
        "question": "Which team wins? Probability for the home team, set before the game.",
        "ratings": "Updated after every day of games, as published.",
        "test_seasons": [min(TEST_SEASONS), max(TEST_SEASONS)],
        "games": len(tested),
        "models": summary,
    })
    for name in summary:
        write(MODELS_DIR / name / "card.json", card(name, games, tested, summary))


if __name__ == "__main__":
    main()
