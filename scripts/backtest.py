"""Test every MLB model on 2015-2026 and rebuild the published files.

    python scripts/backtest.py           # test, then rewrite results and models
    python scripts/backtest.py --check   # test, then compare with what is published
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nocap.mlb import backtest, data, models, ratings  # noqa: E402

TEST_SEASONS = range(2015, 2027)
RESULTS = ROOT / "results" / "mlb-win-probability.json"
STATE = ROOT / "models" / "mlb-ratings.json"
VERSION = "0.1.0"
TOLERANCE = 0.0002

SUMMARIES = {
    "mlb-home-rate": "Gives every home team the recent league-wide home win rate. The baseline the others must beat.",
    "mlb-team-elo": "Rates teams on wins and losses alone, using an Elo rating.",
    "mlb-runs-starters": "Rates teams on the quality of their hitting and pitching, then adjusts for the two starting pitchers.",
    "mlb-ensemble": "Averages mlb-team-elo and mlb-runs-starters on the log-odds scale.",
}
TEAMS = [
    {"name": "home", "description": "Retrosheet id of the home team, such as LAN", "required": True},
    {"name": "away", "description": "Retrosheet id of the away team", "required": True},
]
STARTERS = [
    {
        "name": f"{side}_starter",
        "description": f"Retrosheet id of the {side} starting pitcher, such as yamay001. If missing, the team's usual starter quality is used.",
        "required": False,
    }
    for side in ("home", "away")
]
COMMON_WEAKNESSES = [
    "Does not know about injuries, trades, lineups, bullpen fatigue, or weather.",
    "Slow to react when a roster changes a lot, especially early in a season.",
    "Gives the usual home advantage at neutral sites.",
    "Tested on the regular season only, not the postseason.",
]
STARTER_WEAKNESSES = [
    "Treats a pitcher with no major league starts as average.",
    "Game logs do not separate a starter's innings from the bullpen's, so relief pitching blurs the starter ratings.",
    "The test uses the pitchers who actually started. Announced starters sometimes change.",
]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def iso(date):
    return f"{date // 10000}-{date // 100 % 100:02d}-{date % 100:02d}"


def card(name, games, tested, summary):
    fit_games = games[games["season"] > games["season"].max() - models.FIT_SEASONS]
    uses_starters = name in ("mlb-runs-starters", "mlb-ensemble")
    weaknesses = COMMON_WEAKNESSES + (STARTER_WEAKNESSES if uses_starters else [])
    if name == "mlb-home-rate":
        weaknesses = ["Ignores which teams are playing. Use it only as a comparison."]
    result = {
        "schema_version": "0.1",
        "id": name,
        "version": VERSION,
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
            "details": "results/mlb-win-probability.json",
        },
        "known_weaknesses": weaknesses,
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
    features, state = ratings.build_features(games)
    tested = backtest.walk_forward(games, features, TEST_SEASONS)
    summary = backtest.summarize(tested)

    for name, entry in summary.items():
        print(f"{name:20}", entry["overall"])

    if args.check:
        published = json.loads(RESULTS.read_text())["models"]
        for name, entry in summary.items():
            gap = abs(entry["overall"]["log_loss"] - published[name]["overall"]["log_loss"])
            if gap > TOLERANCE:
                sys.exit(f"{name} is off by {gap:.5f} from the published log loss.")
        print("Matches the published results.")
        return

    write(RESULTS, {
        "question": "Which team wins? Probability for the home team, set before the game.",
        "test_seasons": [min(TEST_SEASONS), max(TEST_SEASONS)],
        "games": len(tested),
        "data_commit": data.COMMIT,
        "models": summary,
    })

    # Weights for the season after the data ends.
    recent = games["season"] > games["season"].max() - models.FIT_SEASONS
    for name, columns in models.MODELS.items():
        weights = models.fit(features.loc[recent, columns], games.loc[recent, "home_win"])
        write(ROOT / "models" / name / "weights.json", {
            "intercept": round(float(weights[0]), 6),
            "coefficients": {c: round(float(w), 6) for c, w in zip(columns, weights[1:])},
        })
    for name in summary:
        write(ROOT / "models" / name / "card.json", card(name, games, tested, summary))

    saved = state.to_dict()
    names = {}
    for side in ("home", "away"):
        names.update(zip(games[f"{side}_starter"], games[f"{side}_starter_name"]))
    write(STATE, {
        "credit": "Derived from Retrosheet data. The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at \"www.retrosheet.org\".",
        "results_through": iso(int(games["date"].max())),
        **saved,
        "starter_names": {k: names[k] for k in saved["starters"]},
    })


if __name__ == "__main__":
    main()
