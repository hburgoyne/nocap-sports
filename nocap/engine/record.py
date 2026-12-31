"""The public record: save predictions before games start, then score them.

Saved files are never edited. For each game, the last prediction saved at least
15 minutes before the start counts. Games with no such prediction are reported
as missed.
"""

from datetime import timedelta

import numpy as np
import pandas as pd

from nocap.engine.predictor import estimate
from nocap.catalog import MODELS_DIR, get_card, list_models, load, season_name, slug
from nocap.scoring import calibration, compare, score
from nocap.stats import expit

LEAD = timedelta(minutes=15)
AHEAD = timedelta(days=2)  # scheduled jobs can run hours late, so predict early
shared_estimate = estimate
ENOUGH = 1000  # games before we call the record evidence, as in docs/model-status.md


def predict_upcoming(schedule, ratings, baseline, now, contributed=(), estimate=estimate, plain=None):
    """One row per model for every game that starts in the next two days.

    `ratings` holds each of our models' ratings files, by model id.
    `contributed` holds (model id, version, function) for each contributed
    model. The function turns these games into (p, low, high) for the home team.
    `estimate` replaces the shared prediction function, for baseball and the NBA.
    `plain` is the version that a league's model had before it used `estimate`. It runs too, for comparison.
    """
    starts = pd.to_datetime(schedule["startDate"], utc=True)
    soon = schedule[(schedule["status"] == "scheduled") & starts.between(now + LEAD, now + AHEAD)]
    soon = soon.sort_values(["startDate", "id"])
    weights = load(MODELS_DIR / baseline / "weights.json")
    home_rate = weights["home_win_rate"] if "home_win_rate" in weights else float(expit(weights["intercept"]))
    versions = {model: get_card(model)["version"] for model in (*ratings, baseline)}
    through = min(rated["results_through"] for rated in ratings.values())
    others = {}
    for model, version, predict in contributed if len(soon) else ():
        try:
            others[model] = predict(soon)
            versions[model] = version
        except Exception as error:  # one broken model must not stop the rest
            # Name the kind of error only: its message could hold raw data, and this log is public.
            print(f"::warning::{model} made no predictions: {type(error).__name__}")
    rows = []
    for i, game in enumerate(soon.to_dict("records")):
        home, away, neutral = slug(game["homeTeam"]), slug(game["awayTeam"]), bool(game["neutralSite"])
        day = pd.Timestamp(game["startDate"]).tz_convert("America/New_York").date()
        guesses = {baseline: (0.5 if neutral else home_rate, None, None)}
        for model, rated in ratings.items():
            p, spread = estimate(home, away, day, neutral, rated)
            guesses[model] = (p, *spread)
            if plain:
                p, spread = shared_estimate(home, away, day, neutral, rated)
                guesses[model, plain] = (p, *spread)
        guesses |= {model: predictions[i] for model, predictions in others.items()}
        for model, (p, low, high) in guesses.items():
            model, version = model if isinstance(model, tuple) else (model, versions[model])
            rows.append({
                "saved_at": now.isoformat(timespec="seconds"), "game_id": game["id"],
                "starts_at": game["startDate"], "home": home, "away": away, "neutral_site": neutral,
                "model": model, "version": version,
                "home_win_probability": p, "low_80": low, "high_80": high,
                "results_through": through,
            })
    return pd.DataFrame(rows)


def settle(saved, schedule):
    """Match finished games to the prediction that counts. Returns those rows and how many games were missed."""
    done = schedule[(schedule["status"] == "final") & (schedule["homePoints"] != schedule["awayPoints"])]
    home_won = done["homePoints"] > done["awayPoints"]
    done = pd.DataFrame({
        "game_id": done["id"],
        "started": pd.to_datetime(done["startDate"], utc=True),
        "winner": np.where(home_won, done["homeTeam"], done["awayTeam"]),
    })
    saved = saved.assign(saved_at=pd.to_datetime(saved["saved_at"], utc=True))
    done = done[done["started"] >= saved["saved_at"].min() + LEAD]
    counts = saved.merge(done, on="game_id")
    counts = counts[counts["saved_at"] + LEAD <= counts["started"]].sort_values("saved_at")
    counts = counts.drop_duplicates(["game_id", "model", "version"], keep="last")
    # By name, because the source sometimes swaps home and away at neutral sites.
    counts["home_win"] = (counts["winner"].map(slug) == counts["home"]).astype(int)
    counts["date"] = counts["started"].dt.tz_convert("America/New_York").dt.date
    return counts, len(done) - counts["game_id"].nunique()


def summarize(saved, schedule, baseline, now):
    """Totals only. The data's terms do not clearly allow a list of every result."""
    counts, missed = settle(saved, schedule)
    simple = counts[counts["model"] == baseline].drop_duplicates("game_id", keep="last").set_index("game_id")["home_win_probability"]
    models, cards = [], {card["id"]: card for card in list_models()}
    for (model, version), part in counts.groupby(["model", "version"]):
        part = part.assign(**{model: part["home_win_probability"], baseline: part["game_id"].map(simple)})
        card = cards.get(model, {"author": {"name": ""}, "status": {"status": ""}})
        entry = {"model": model, "version": version, "status": card["status"]["status"],
                 "author": card["author"]["name"], "games": len(part), **score(part[model], part["home_win"])}
        if model != baseline:
            entry["baseline_log_loss"] = score(part[baseline], part["home_win"])["log_loss"]
            entry["comparison"] = compare(part, model, baseline)
            entry["calibration"] = calibration(part[model], part["home_win"], edges=np.linspace(0, 1, 6))
        models.append(entry)
    return {
        "updated_at": now.isoformat(timespec="seconds"),
        "first_saved_at": saved["saved_at"].min(),
        "main_measure": "log_loss",
        "games_scored": int(counts["game_id"].nunique()),
        "games_missed": missed,
        "models": models,
    }


def page(summaries):
    """The record branch's README. `summaries` maps (league, its name, season, credit) to a summary."""
    lines = ["# 🧢 No Cap: live record", "", "Predictions saved before each game, and scored after it.", ""]
    for (league, name, season, _), summary in summaries.items():
        lines += [
            f"## {name}, {season_name(league, season)}", "",
            f"**{summary['games_scored']:,} games scored, {summary['games_missed']:,} missed.** "
            + (f"**Too few to judge a model by.** We will call it evidence at {ENOUGH:,}. " if summary["games_scored"] < ENOUGH else "") +
            f"Updated {summary['updated_at'][:10]}. Details: [{league}/summary.json]({league}/summary.json).", "",
            "| Model | Version | Status | Author | Games | Log loss | Accuracy |", "|---|---|---|---|---|---|---|",
            *(f"| `{m['model']}` | {m['version']} | {m['status']} | {m['author']} | {m['games']:,} | {m['log_loss']:.4f} | {m['accuracy']:.1%} |"
              for m in summary["models"]),
            "",
        ]
    lines += [
        "Lower log loss is better, and it is the main measure. Compare models only on the same games: "
        "each `summary.json` has the baseline's score on each model's games, and the margin of error once there are 10 days of games. "
        "A few hundred games can still mislead.", "",
        "## Rules", "",
        "- Saved predictions are never edited. Each `.csv` file is one run, and this branch's history shows when it was added.",
        "- For each game, the last prediction saved at least 15 minutes before the start counts.",
        "- A game with no prediction in time counts as missed. It is never filled in later.",
        "- A changed model gets a new version number and its own row.",
        "- [How models become primary, and when they retire](https://github.com/hburgoyne/nocap-sports/blob/main/docs/model-status.md).",
        "- With many models, one will look best by luck. Check the margin of error before you believe a ranking.",
        "- Anyone can [add a college model](https://github.com/hburgoyne/nocap-sports/blob/main/docs/add-a-model.md).",
        "- Only college games between two Division I teams count.",
        "- NBA version 0.2.0 counts who is out, by our injury list that day. Version 0.1.0 does not, and runs beside it to show what that is worth.",
        "- Baseball predictions are saved without the starting pitchers, because we have no source that names them in time.", "",
        "Code: [nocap-sports](https://github.com/hburgoyne/nocap-sports). "
        + " ".join(dict.fromkeys(credit for *_, credit in summaries)),
    ]
    return "\n".join(lines) + "\n"
