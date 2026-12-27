"""Test a contributed college model. See docs/add-a-model.md. Needs CBBD_API_KEY.

    python scripts/test_model.py my_model            # develop: scores 2010-2015
    python scripts/test_model.py my_model --final    # once: scores 2016-2026 and writes its card
"""

import argparse

import pandas as pd
from backtest_cbb import DATA_SOURCES, GAME_CARD, TEST_SEASONS, load, period, scores, write

from nocap.catalog import MODELS_DIR
from nocap.cbb import community, data
from nocap.scoring import compare, score

PRACTICE_SEASONS = range(2010, 2016)
BASELINE = "cbb-home-rate"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", choices=community.names())
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    seasons = TEST_SEASONS if args.final else PRACTICE_SEASONS

    history = games, _, _ = load(range(data.FIRST_SEASON, max(seasons) + 1))
    module, model = community.module(args.name), community.model_id(args.name)
    answers = community.replay(module.Model(), *history, seasons)
    tested = games.loc[list(answers)].copy()
    tested[model] = pd.Series({row: p for row, (p, _, _) in answers.items()})

    # The baseline: the home win rate over the 10 seasons before, and 50% at neutral sites.
    at_home = games[games["at_home"] == 1]
    rates = {s: at_home.loc[at_home["season"].between(s - 10, s - 1), "home_win"].mean() for s in seasons}
    tested[BASELINE] = tested["season"].map(rates).where(tested["at_home"] == 1, 0.5)

    comparison = compare(tested, model, BASELINE)
    result, baseline = scores(tested, model), score(tested[BASELINE], tested["home_win"])["log_loss"]
    print(f"{len(tested):,} games, {min(seasons)}-{max(seasons)}")
    print(f"{model}: {result['overall']}")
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
    print(f"Wrote {MODELS_DIR / model}")


if __name__ == "__main__":
    main()
