"""Test a contributed college model. See docs/add-a-model.md. Needs CBBD_API_KEY.

    python scripts/test_model.py my_model            # develop: scores 2010-2023
    python scripts/test_model.py my_model --final    # once: scores 2016-2026 and writes its card
"""

import argparse
from datetime import date

import pandas as pd
from basketball import period, scores, write

from nocap.basketball import backtest
from nocap.catalog import MODELS_DIR, statuses
from nocap.cbb import community, data
from nocap.cbb.models import BASELINE, DATA_SOURCES, FIT_SEASONS, GAME_CARD, PRACTICE_SEASONS, TEST_SEASONS, UNSEEN_SEASONS
from nocap.scoring import compare, score


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", choices=community.names())
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    seasons = TEST_SEASONS if args.final else PRACTICE_SEASONS

    history = games, _, _ = data.load(range(data.FIRST_SEASON, max(seasons) + 1))
    module, model = community.module(args.name), community.model_id(args.name)
    answers = community.replay(module.Model(), *history, seasons)
    tested = games.loc[list(answers)].copy()
    tested[model] = pd.Series({row: p for row, (p, _, _) in answers.items()})

    # The baseline: the home win rate over the 10 seasons before, and 50% at neutral sites.
    tested[BASELINE] = backtest.baseline(games, FIT_SEASONS)[tested.index]

    comparison = compare(tested, model, BASELINE)
    result, baseline = scores(tested, model, UNSEEN_SEASONS), score(tested[BASELINE], tested["home_win"])["log_loss"]
    print(f"{len(tested):,} games, {min(seasons)}-{max(seasons)}")
    print(f"{model}: {result['overall']}")
    if args.final:
        print(f"On 2024-2026 only: {result['unseen_seasons']}")
    print(f"{BASELINE}: log loss {baseline}")
    print("Difference:", comparison)
    if not args.final:
        return
    if result["overall"]["log_loss"] >= baseline:
        raise SystemExit("It did not beat the baseline, so no card was written.")

    about = module.ABOUT
    write(MODELS_DIR / model / "results.json", {**result, "comparisons": [comparison]})
    write(MODELS_DIR / model / "card.json", {
        "schema_version": "0.1",
        "id": model,
        "version": about["version"],
        "author": about["author"],
        "summary": about["summary"],
        **GAME_CARD,
        "training_period": period(games),
        "data_sources": DATA_SOURCES,
        "evaluation": {
            "method": "walk_forward",
            "test_period": period(tested),
            "sample_size": len(tested),
            "metric": "log_loss",
            "score": result["overall"]["log_loss"],
            "baseline": {"name": BASELINE, "score": baseline},
            "reproduce": f"python scripts/test_model.py {args.name} --final",
            "details": f"nocap/models/{model}/results.json",
        },
        "uncertainty": {"scale": f"{about['range']} (set by the author, not tested by No Cap)"},
        "known_weaknesses": about["known_weaknesses"],
        **({"built_from": about["built_from"]} if "built_from" in about else {}),
        "license": "MIT",
    })
    known = statuses()
    known.setdefault(model, {"status": "proposed", "since": date.today().isoformat()})
    write(MODELS_DIR / "status.json", known)
    print(f"Wrote {MODELS_DIR / model}")


if __name__ == "__main__":
    main()
