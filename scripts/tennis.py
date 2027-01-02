"""What scripts/league.py runs for tennis: test a tour's model, or publish its ratings for today."""

import functools
import json
from datetime import timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
from ranges import line

from nocap.catalog import MODELS_DIR, current_season, slug
from nocap.engine import schedule
from nocap.scoring import calibration, compare, score
from nocap.tennis import backtest, data, models
from nocap.tennis.predictor import DAY_ONE
from nocap.tennis.ratings import SURFACES

LEAD = timedelta(hours=1)  # tennis starts move with the matches before them, so the live record wants an earlier prediction


def parts(tour):
    """A tour's data and settings, as the shared scripts expect them."""
    return SimpleNamespace(read_schedule=functools.partial(data.read_schedule, tour)), models.about(tour)


def publish(tour, folder, now):
    """Today's ratings: every active player's levels and how sure we are, and the matches ahead."""
    season = current_season(tour, now)
    matches = data.load(tour, range(data.FIRST_SEASON, season + 1))
    _, ratings = backtest.rate(matches, models.SETTINGS[tour])
    listed, known = data.read_schedule(tour, season), data.names(tour)
    starts = pd.to_datetime(listed["startDate"], utc=True)
    ahead = listed.assign(starts=starts)[(listed["status"] == "scheduled") & (starts > now - timedelta(days=1))].sort_values(["starts", "id"])
    # The source can take most of a day to add a result, so only older ones count as missing.
    checks = {"missing_results": schedule.missing_results(listed, now - timedelta(days=1)), "old_inputs": data.old_inputs(tour)}
    schedule.report(checks)
    playing = pd.unique(ahead[["homeTeamId", "awayTeamId"]].to_numpy().ravel())
    since = (now.date() - DAY_ONE).days - models.ACTIVE
    folder.mkdir(exist_ok=True)
    (folder / f"{models.model(tour)}.json").write_text(json.dumps({
        "credit": models.CREDIT,
        "model": models.model(tour),
        "league": tour,
        "season": season,
        "updated_at": now.isoformat(timespec="seconds"),
        "results_through": matches["date"].iloc[-1],
        **checks,
        "upcoming": [{
            "a": slug(m["homeTeam"]), "b": slug(m["awayTeam"]), "starts_at": m["startDate"], "time_set": not m["startTimeTbd"],
            "event": m["event"], "round": m["round"] if isinstance(m["round"], str) else None,
            "surface": m["surface"] if m["surface"] in SURFACES else None, "best_of": 5 if m["five"] else 3,
        } for m in ahead.to_dict("records")],
        # Levels: overall, and how much better on hard, clay, and grass. Row i of the covariance holds columns 0 to i.
        "players": [{
            "id": slug(known[player]), "name": known[player], "levels": [round(v, 2) for v in level],
            "covariance": [[round(v, 2) for v in row[: i + 1]] for i, row in enumerate(ratings.spread[player])],
            "last_match": (DAY_ONE + timedelta(days=int(ratings.seen[player]))).isoformat(),
        } for player, level in ratings.level.items() if ratings.seen[player] >= since] + [
            # Someone with a match ahead and none behind, whom the predictor treats as a newcomer
            {"id": slug(known[player]), "name": known[player], "last_match": None}
            for player in playing if ratings.seen.get(player, since - 1) < since],
    }, separators=(",", ":"), allow_nan=False))
    print(f"{tour}: {sum(day >= since for day in ratings.seen.values())} players through {matches['date'].iloc[-1]}, and {len(ahead)} matches ahead.")


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def scored(table, column):
    return {"games": len(table), **score(table[column], table["home_win"])}


def groups(table):
    """The ways we split a test: {name: {group: its matches}}."""
    known = pd.qcut(table["variance"], 3, labels=["best known", "middle", "least known"])
    return {
        "by_season": dict(list(table.groupby(table["season"].astype(str)))),
        "by_surface": dict(list(table.groupby(table["surface"].fillna("unknown")))),
        "by_length": dict(list(table.groupby(table["five"].map({True: "best of five", False: "best of three"})))),
        "by_how_well_known": dict(list(table.groupby(known.astype(str)))),
        "by_matches_before": dict(list(table.groupby(pd.cut(table["fewest"], [-1, 0, 9, 49, 9999], labels=["a newcomer", "1 to 9", "10 to 49", "50 or more"]).astype(str)))),
    }


def test(tour):
    """Walk forward through the test seasons, on main-draw matches, and write the model's files."""
    settings, name, baseline = models.SETTINGS[tour], models.model(tour), f"{tour}-coin-flip"
    matches = data.load(tour, range(data.FIRST_SEASON, max(models.TEST_SEASONS) + 1))
    rated, _ = backtest.rate(matches, settings)
    x = backtest.features(rated["gap"], rated["variance"], matches["five"], settings.noise)
    p, weights = backtest.walk_forward(matches, x, [*models.TEST_SEASONS, max(models.TEST_SEASONS) + 1], models.FIT_SEASONS)
    table = matches.join(rated).assign(**{name: p, baseline: 0.5, "fewest": played_before(matches)})
    table["date"] = table["date"].str.replace("-", "").astype(int)
    everything = table[table["season"].isin(models.TEST_SEASONS)]
    tested = everything[everything["main"]]
    unseen = tested[tested["season"].isin(models.UNSEEN_SEASONS)]
    span = [min(models.UNSEEN_SEASONS), max(models.UNSEEN_SEASONS)]

    def results(model):
        return {"overall": score(tested[model], tested["home_win"]), "unseen_seasons": {"seasons": span, **scored(unseen, model)}}

    def shares(part):  # the calibration of the favorite, because which player comes first means nothing
        favorite = part[name].where(part[name] > 0.5, 1 - part[name])
        return calibration(favorite, part["home_win"].where(part[name] > 0.5, 1 - part["home_win"]), edges=np.linspace(0.5, 1, 6))

    qualifying = everything[~everything["main"]]
    print(f"{tour}: weights {weights[max(models.TEST_SEASONS) + 1].round(4).tolist()}")
    ours = {
        **results(name), "comparisons": [compare(tested, name, baseline), {**compare(unseen, name, baseline), "seasons": span}],
        **{split: {group: scored(part, name) for group, part in found.items()} for split, found in groups(tested).items()},
        "unseen_by": {split: {group: scored(part, name) for group, part in found.items()} for split, found in groups(unseen).items() if split != "by_season"},
        "calibration": shares(tested), "unseen_calibration": shares(unseen),
        "qualifying": {"seasons": [int(qualifying["season"].min()), int(qualifying["season"].max())], **scored(qualifying, name)},
    }
    write(MODELS_DIR / name / "weights.json", {
        "gap": round(float(weights[max(weights)][0]), 5), "five": round(float(weights[max(weights)][1]), 5), "wider": models.WIDER[tour]})
    write(MODELS_DIR / baseline / "weights.json", {"home_win_rate": 0.5})
    write(MODELS_DIR / f"{tour}-results.json", {
        "question": "Who wins the match, if it is completed? Main-draw singles, set before the match.",
        "ratings": "Updated after every day of matches, as published.",
        "test_seasons": [min(models.TEST_SEASONS), max(models.TEST_SEASONS)],
        "games": len(tested),
        "models": {baseline: results(baseline), name: ours},
    })
    for model in (name, baseline):
        write(MODELS_DIR / model / "card.json", card(tour, model, matches, tested, ours if model == name else results(baseline)))
    print(json.dumps({key: value for key, value in ours.items() if key != "by_season"}))
    left_out(tour)


def played_before(matches):
    """How many completed matches the less experienced player had played before this one, in our data."""
    count, found = {}, []
    for a, b in zip(matches["a"], matches["b"]):
        found.append(min(count.get(a, 0), count.get(b, 0)))
        count[a], count[b] = count.get(a, 0) + 1, count.get(b, 0) + 1
    return found


def left_out(tour):
    """How many matches we leave out of training and scoring, and why."""
    every = pd.concat([data.read(tour, season) for season in models.TEST_SEASONS])
    main = every[every["main"]]
    print(f"{tour}: main-draw matches by how they ended: {main['outcome'].value_counts(dropna=False).to_dict()}")


def card(tour, model, matches, tested, found):
    kind = model.removeprefix(f"{tour}-")
    fitted = matches[matches["season"] > matches["season"].max() - models.FIT_SEASONS]
    return {
        "schema_version": "0.1", "id": model, "version": models.VERSION,
        "author": {"name": "No Cap", "url": "https://github.com/hburgoyne/nocap-sports"},
        "summary": models.SUMMARIES[kind].format(models.TOURS[tour]),
        **models.match_card(tour),
        "training_period": {"start": fitted["date"].min(), "end": fitted["date"].max()},
        "data_sources": models.DATA_SOURCES,
        "evaluation": {
            "method": "walk_forward",
            "test_period": {"start": str(pd.Timestamp(str(tested["date"].min())).date()), "end": str(pd.Timestamp(str(tested["date"].max())).date())},
            "sample_size": len(tested), "metric": "log_loss", "score": found["overall"]["log_loss"],
            "baseline": {"name": f"{tour}-coin-flip", "score": score(tested[f"{tour}-coin-flip"], tested["home_win"])["log_loss"]},
            "reproduce": f"python scripts/league.py {tour}", "details": f"nocap/models/{tour}-results.json",
        },
        "uncertainty": {"scale": "none measured: a comparison only" if kind == "coin-flip" else
                        "variance in points squared, for every player, in the daily ratings file"},
        "known_weaknesses": models.WEAKNESSES[kind],
        **({} if kind == "coin-flip" else {"experiments": "https://raw.githubusercontent.com/hburgoyne/nocap-sports/main/experiments/tennis.md"}),
        "license": "MIT",
    }


def ranges(tour):
    """How wrong the ratings are about players, over what they claim. See scripts/ranges.py."""
    settings = models.SETTINGS[tour]
    matches = data.load(tour, range(data.FIRST_SEASON, max(models.TEST_SEASONS) + 1))
    rated, _ = backtest.rate(matches, settings)
    x = backtest.features(rated["gap"], rated["variance"], matches["five"], settings.noise)
    _, weights = backtest.walk_forward(matches, x, models.TEST_SEASONS, models.FIT_SEASONS)
    for name, seasons in (("Practice", models.PRACTICE_SEASONS), ("Later", models.UNSEEN_SEASONS)):
        found = backtest.shared_error(matches, settings, weights, seasons)
        found[["top", "win_top"]] /= models.WIDER[tour]
        found["variance"] *= models.WIDER[tour]
        line(f"{tour}, {name.lower()} seasons", found)
        for group, part in found.groupby(pd.qcut(found["variance"], 3, labels=["Best known", "Middle", "Least known"]), observed=True):
            line(f"  {group}", part)
