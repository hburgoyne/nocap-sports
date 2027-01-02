"""Save the private tennis challenger's forecasts beside the published ones, and compare them once it is time.

    python scripts/challenger.py save atp ratings/   # the daily job runs this, after the public record is out
    python scripts/challenger.py try atp ratings/    # the same, without saving
    python scripts/challenger.py report atp          # counts, and the comparison once its review date has come

The rules, set before any result, are in docs/tennis-challenger.md. Each run is one file in the private
archive that is never replaced, so a retry adds a copy and the last one before the match counts. Needs
SUPABASE_SECRET_KEY. Prints totals only, because the logs are public.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import archive
import pandas as pd
import tennis

from nocap.catalog import TENNIS, current_season, slug
from nocap.engine import record
from nocap.scoring import compare, score
from nocap.stats import logit
from nocap.tennis import challenger, data, models, predictor

FOLDER = "tennis-challenger"
REVIEWS = ("2027-12-01", "2028-12-01", "2029-12-01")  # the comparison is hidden before the first
KEPT = ["event", "event_id", "round", "main", "surface", "five", "listedStart"]


def predict(tour, ratings, now):
    """Every match that the public record would predict now, with the published forecast and both private ones, from one set of inputs."""
    season = ratings["season"]
    matches = data.load(tour, range(data.FIRST_SEASON, season + 1))
    if matches["date"].iloc[-1] != ratings["results_through"]:
        raise ValueError("The results on this machine are not the ones that the ratings used.")
    memory, schedule = challenger.remember(matches), data.read_schedule(tour, season)
    found = {}  # one forecast for each match, whichever model asks

    def one(match):
        if match["id"] not in found:
            day = pd.Timestamp(match["startDate"]).tz_convert(predictor.ZONE).date()
            ours = next(m for m in ratings["upcoming"] if {m["a"], m["b"]} == {slug(match["homeTeam"]), slug(match["awayTeam"])})  # as the record does
            found[match["id"]] = challenger.forecast(
                slug(match["homeTeam"]), slug(match["awayTeam"]), (match["homeTeamId"], match["awayTeamId"]), day, ours["surface"], ours["best_of"] == 5, ratings, memory)
        return found[match["id"]]

    private = [(name, challenger.VERSION, lambda games, name=name: [one(match)[name] for match in games.to_dict("records")]) for name in challenger.names(tour)]
    rows = record.predict_upcoming(schedule, {models.model(tour): ratings}, f"{tour}-coin-flip", now, private, predictor.estimate, None, tennis.LEAD, predictor.ZONE)
    if rows.empty:
        return rows
    revised = {int(m["match_id"]): m["updated_at"] for m in data.raw(tour, season)}
    about = schedule.drop_duplicates("id", keep="last").set_index("id")[KEPT]
    return rows[rows["model"] != f"{tour}-coin-flip"].join(about, on="game_id").assign(
        tour=tour, season=season, listing_updated_at=lambda t: t["game_id"].map(revised), ratings_updated_at=ratings["updated_at"],
        old_inputs=bool(ratings["old_inputs"]))


def save(tour, folder, keep=True):
    path = Path(folder) / f"{models.model(tour)}.json"
    if not path.exists():
        return print("No ratings today, so nothing to compare.")
    now = datetime.now(timezone.utc)
    rows = predict(tour, json.loads(path.read_text()), now)
    if rows.empty:
        return print(f"{tour}: no matches to forecast.")
    if keep:
        here = archive.RAW / FOLDER
        here.mkdir(parents=True, exist_ok=True)
        rows.to_csv(here / f"{tour}-{now:{archive.TIME}}.csv", index=False)
        archive.save(FOLDER, now)
    counts = rows.groupby("model")["game_id"].nunique()
    matches, missing = rows["game_id"].nunique(), [name for name in challenger.names(tour) if counts.get(name, 0) < rows["game_id"].nunique()]
    print(f"{tour}: {'saved' if keep else 'tried'} {matches} matches, each forecast {len(counts)} ways.")
    if missing:
        raise ValueError(f"No forecast from {', '.join(missing)}. The published one was saved without it.")


def pairs(saved, schedule, tour):
    """Finished matches with the published and the private forecasts from one run, the last in time. Also how many were missed, and why.

    Every rule is the public record's. A run that lacks either forecast of a match does not count for it.
    """
    ours, (new, wider) = models.model(tour), challenger.names(tour)
    versions = {ours: challenger.AGAINST, new: challenger.VERSION, wider: challenger.VERSION}
    saved = saved[saved["version"] == saved["model"].map(versions)]
    both = saved[saved["model"].isin((ours, new))].groupby(["saved_at", "game_id"])["model"].nunique()
    whole = saved[pd.MultiIndex.from_frame(saved[["saved_at", "game_id"]]).isin(both[both == 2].index)]
    counts, missed = record.settle(whole, schedule, tennis.LEAD)
    table = counts.pivot(index="game_id", columns="model", values="home_win_probability").reindex(columns=list(versions))
    about = counts[counts["model"] == ours].set_index("game_id")
    table = table.join(about[["home_win", "event_id", "main", "surface", "saved_at"]])
    return table, {"unpaired_forecasts": int((both < 2).sum()), "missed": missed, **record.reasons(whole, schedule, counts, tennis.LEAD)}


def report(tour, now=None):
    now = now or datetime.now(timezone.utc)
    archive.restore(FOLDER, archive.RAW, now)
    files = sorted((archive.RAW / FOLDER).glob(f"{tour}-*.csv"))
    if not files:
        return print(f"{tour}: nothing saved yet.")
    saved = pd.concat(map(pd.read_csv, files), ignore_index=True)
    schedule = pd.concat([data.read_schedule(tour, season) for season in range(saved["season"].min(), current_season(tour, now) + 1)], ignore_index=True)
    table, why = pairs(saved, schedule, tour)
    main = table["main"].astype(bool)
    print(f"{tour}: {len(files)} runs since {saved['saved_at'].min()}. {main.sum()} finished main-draw matches have both forecasts, and {(~main).sum()} in qualifying. {json.dumps(why)}")
    if f"{now:%Y-%m-%d}" < REVIEWS[0]:
        return print(f"No scores before {REVIEWS[0]}: see docs/tennis-challenger.md.")
    ours, new = models.model(tour), challenger.names(tour)[0]
    for name, part in (("Main draws", table[main]), ("Qualifying", table[~main])):
        if len(part):
            # Whole tournaments are redrawn together, because one tournament's matches are related
            found = compare(part.assign(date=part["event_id"]), new, ours)
            print(f"{name}: {len(part)} matches in {part['event_id'].nunique()} tournaments. {found}. Published {score(part[ours], part['home_win'])}, challenger {score(part[new], part['home_win'])}.")
            for model in (ours, new):  # 1 and above 1 mean: claims are right, and too timid
                favorite = part[model] > 0.5
                print(f"  {model}: favorites given {part[model].where(favorite, 1 - part[model]).mean():.3f}, and won {part['home_win'].where(favorite, 1 - part['home_win']).mean():.3f}")
    print("The two differ by more than 0.1 in log-odds in", f"{((logit(table[new]) - logit(table[ours])).abs() > 0.1).mean():.0%} of matches.")


if __name__ == "__main__":
    action, tour, *rest = sys.argv[1:]
    if tour not in TENNIS or action not in ("save", "try", "report"):
        sys.exit(__doc__)
    if action != "try" and not os.environ.get("SUPABASE_SECRET_KEY"):
        sys.exit("Set SUPABASE_SECRET_KEY first.")
    report(tour) if action == "report" else save(tour, *rest, keep=action == "save")
