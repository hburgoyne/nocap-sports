"""Test every MLB model on 2015-2026 and rebuild the published files.

    python scripts/backtest.py           # test, then rewrite results and models
    python scripts/backtest.py --check   # test, then compare with what is published
"""

import argparse
import json
import sys

from nocap.catalog import MODELS_DIR
from nocap.mlb import backtest, data, models, uncertainty
from nocap.mlb.predictor import RATINGS, RESULTS
from nocap.mlb.ratings import run_margin
from nocap.scoring import score

TEST_SEASONS = range(2015, 2027)
FIRST_MEASURED = min(TEST_SEASONS) - models.FIT_SEASONS
VERSION = "0.3.0"
TOLERANCE = 0.0002

USES_STARTERS = ("mlb-runs-starters", "mlb-ensemble")
SUMMARIES = {
    "mlb-home-rate": "Gives every home team the recent league-wide home win rate. The baseline the others must beat.",
    "mlb-team-elo": "Rates teams on wins and losses alone, using an Elo rating.",
    "mlb-runs-starters": "Rates teams on the quality of their hitting and pitching, then adjusts for the two starting pitchers.",
    "mlb-ensemble": "Averages mlb-team-elo and mlb-runs-starters on the log-odds scale.",
}
TEAMS = [
    {"name": "home", "description": "Home team name or abbreviation", "required": True},
    {"name": "away", "description": "Away team name or abbreviation", "required": True},
]
STARTERS = [
    {
        "name": f"{side}_starter",
        "description": f"Name or Retrosheet id of the {side} starting pitcher. If missing, the team's usual starter quality is used.",
        "required": False,
    }
    for side in ("home", "away")
]
COMMON_WEAKNESSES = [
    "Does not know about injuries, trades, lineups, bullpen fatigue, or weather.",
    "During a season, it learns from final scores only, not from how each team hit and pitched.",
    "Gives the usual home advantage at neutral sites.",
    "Tested on the regular season only, not the postseason.",
]
STARTER_WEAKNESSES = [
    "Rates starting pitchers on past seasons only, so it misses how they have pitched this year.",
    "Treats a pitcher with no major league starts as average.",
    "Game logs do not separate a starter's innings from the bullpen's, so relief pitching blurs the starter ratings.",
    "The test uses the pitchers who actually started. Announced starters sometimes change.",
]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def iso(date):
    return f"{date // 10000}-{date // 100 % 100:02d}-{date % 100:02d}"


def card(name, games, tested, summary, spread):
    fit_games = games[games["season"] > games["season"].max() - models.FIT_SEASONS]
    uses_starters = name in USES_STARTERS
    weaknesses = COMMON_WEAKNESSES + (STARTER_WEAKNESSES if uses_starters else [])
    if name == "mlb-home-rate":
        weaknesses = ["Ignores which teams are playing. Use it only as a comparison."]
    result = {
        "schema_version": "0.1",
        "id": name,
        "version": VERSION,
        "author": {"name": "No Cap", "url": "https://github.com/hburgoyne/nocap-sports"},
        "summary": SUMMARIES[name],
        "sport": "baseball",
        "league": "MLB",
        "question_types": ["winner"],
        "inputs": TEAMS + (STARTERS if uses_starters else []),
        "training_period": {
            "start": iso(int(fit_games["date"].min())),
            "end": iso(int(fit_games["date"].max())),
        },
        "data_sources": [{
            "name": "Retrosheet game logs, via the Chadwick Bureau's public copy",
            "license": "Free to use, including commercially, with Retrosheet's credit statement. See docs/data-sources.md.",
            "url": "https://www.retrosheet.org/",
        }],
        "evaluation": {
            "method": "walk_forward",
            "test_period": {
                "start": iso(int(tested["date"].min())),
                "end": iso(int(tested["date"].max())),
            },
            "sample_size": len(tested),
            "metric": "log_loss",
            "score": summary[name]["overall"]["log_loss"],
            "baseline": {
                "name": "mlb-home-rate",
                "score": summary["mlb-home-rate"]["overall"]["log_loss"],
            },
            "reproduce": "python scripts/backtest.py --check",
            "details": "nocap/models/mlb-results.json",
        },
        "uncertainty": {
            "scale": "variance on the log-odds scale, for each team and each starter in a game",
            **{k: round(v, 5) for k, v in spread.items()},
        },
        "known_weaknesses": weaknesses,
        "experiments": "https://raw.githubusercontent.com/hburgoyne/nocap-sports/main/experiments/mlb.md",
        "license": "MIT",
    }
    if name == models.ENSEMBLE:
        result["built_from"] = [f"{m}@{VERSION}" for m in models.ENSEMBLE_OF]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    games = data.load_games()
    daily, state = backtest.build_features(games)
    monthly, _ = backtest.build_features(games, wait="month")

    seasons = range(FIRST_MEASURED, max(TEST_SEASONS) + 1)
    tested = backtest.walk_forward(games, daily, TEST_SEASONS)
    nameless = backtest.walk_forward(games, daily, TEST_SEASONS, used=daily.assign(starter_diff=0.0))

    # Uncertainty is measured with ratings held still for a month. See uncertainty.py.
    results = backtest.walk_forward(games, daily, seasons, used=monthly)
    unnamed = backtest.walk_forward(games, daily, seasons, used=monthly.assign(starter_diff=0.0))
    margins = games.loc[results.index].apply(run_margin, axis=1)
    runs = uncertainty.shared_misses(results, margins - monthly.loc[results.index, "run_diff"])

    def spread(predicted, name, before):
        wins = uncertainty.shared_misses(predicted, uncertainty.win_misses(predicted, name))
        return {s: uncertainty.variances(wins, runs, range(s - models.FIT_SEASONS, s)) for s in before}

    summary, spreads = backtest.summarize(tested), {}
    upcoming = max(TEST_SEASONS) + 1  # the season after the data ends
    for name, entry in summary.items():
        found = spread(results, name, [*TEST_SEASONS, upcoming])
        entry["uncertainty_test"] = uncertainty.coverage(results[results["season"].isin(TEST_SEASONS)], name, found)
        spreads[name] = found[upcoming]
        if name in USES_STARTERS:
            entry["if_starters_unnamed"] = score(nameless[name], nameless["home_win"])
            hidden = spread(unnamed, name, [upcoming])[upcoming]["starter"]
            spreads[name]["starter_unnamed"] = max(hidden, spreads[name]["starter"])

    for name, entry in summary.items():
        print(f"{name:20}", entry["overall"], entry["uncertainty_test"])

    if args.check:
        published = json.loads(RESULTS.read_text())["models"]
        for name, entry in summary.items():
            gap = abs(entry["overall"]["log_loss"] - published[name]["overall"]["log_loss"])
            if gap > TOLERANCE:
                sys.exit(f"{name} is off by {gap:.5f} from the published log loss.")
            key = "inside_80_with_uncertainty"
            gap = abs(entry["uncertainty_test"][key] - published[name]["uncertainty_test"][key])
            if gap > 0.005:
                sys.exit(f"{name} is off by {gap:.4f} from the published uncertainty test.")
        print("Matches the published results.")
        return

    write(RESULTS, {
        "question": "Which team wins? Probability for the home team, set before the game.",
        "ratings": "Teams move with every final score, as published. Box scores and pitchers count only once a season is over.",
        "test_seasons": [min(TEST_SEASONS), max(TEST_SEASONS)],
        "games": len(tested),
        "data_commit": data.COMMIT,
        "models": summary,
    })

    # Weights for the season after the data ends.
    recent = games["season"] > games["season"].max() - models.FIT_SEASONS
    for name, columns in models.MODELS.items():
        weights = models.fit(daily.loc[recent, columns], games.loc[recent, "home_win"])
        write(MODELS_DIR / name / "weights.json", {
            "intercept": round(float(weights[0]), 6),
            "coefficients": {c: round(float(w), 6) for c, w in zip(columns, weights[1:])},
        })
    for name in summary:
        write(MODELS_DIR / name / "card.json", card(name, games, tested, summary, spreads[name]))

    saved = state.to_dict()
    names = {}
    for side in ("home", "away"):
        names.update(zip(games[f"{side}_starter"], games[f"{side}_starter_name"]))
    write(RATINGS, {
        "credit": "The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at \"www.retrosheet.org\".",
        "results_through": iso(int(games["date"].max())),
        **saved,
        "starter_names": {k: names[k] for k in saved["starters"]},
    })


if __name__ == "__main__":
    main()
