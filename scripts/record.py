"""Save predictions for a league's next two days of games, and score finished ones.

    python scripts/record.py cbb ratings/ record/

Run it after `league.py LEAGUE --ratings`, which downloads the schedule, and for
college after contributed.py, which runs the contributed models.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from league import parts

from nocap.catalog import TENNIS
from nocap.engine import record
from nocap.mlb import daily, predictor as mlb
from nocap.nba import injuries, predictor as nba
from nocap.tennis import predictor as tennis_predictor


def main(league, ratings_folder, folder):
    now, (data, about) = datetime.now(timezone.utc), parts(league)
    ratings = {name: json.loads(path.read_text()) for name in about.SETTINGS
               if (path := Path(ratings_folder) / f"{name}.json").exists()}
    if not ratings:
        return print("No ratings today, so nothing to predict.")
    if league == "nba":  # who is out is not in the published file
        ratings = {name: injuries.join(rated, injuries.read_current()) for name, rated in ratings.items()}
    lead, zone = record.LEAD, record.EASTERN
    if league in TENNIS:
        import tennis

        lead, zone = tennis.LEAD, tennis_predictor.ZONE
    season, folder = next(iter(ratings.values()))["season"], Path(folder)
    schedule = (daily if league == "mlb" else data).read_schedule(season)
    estimate = {"atp": tennis_predictor.estimate, "mlb": mlb.estimate, "nba": nba.estimate, "wta": tennis_predictor.estimate}.get(league, record.estimate)

    runs = folder / league / str(season)
    runs.mkdir(parents=True, exist_ok=True)
    contributed = contributed_models(Path("contributed.csv")) if league == "cbb" else []
    upcoming = record.predict_upcoming(schedule, ratings, about.BASELINE, now, contributed, estimate, getattr(about, "PLAIN_VERSION", None), lead, zone)
    if len(upcoming):
        upcoming.to_csv(runs / f"{now:%Y-%m-%dT%H%M%SZ}.csv", index=False, float_format="%.5f")

    files = sorted(runs.glob("*.csv"))
    if not files:
        return print("No games to predict yet.")
    summary = record.summarize(pd.concat(map(pd.read_csv, files)), schedule, about.BASELINE, now, lead)
    summary = {"league": about.NAME, "season": season, "credit": about.CREDIT, **summary}
    (folder / league / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    every = {path.parent.name: json.loads(path.read_text()) for path in sorted(folder.glob("*/summary.json"))}
    (folder / "README.md").write_text(record.page(
        {(name, s["league"], s["season"], s["credit"]): s for name, s in every.items()}
    ))
    print(f"Predicted {upcoming['game_id'].nunique() if len(upcoming) else 0} games with {1 + len(ratings) + len(contributed)} models. "
          f"Scored {summary['games_scored']}, missed {summary['games_missed']}.")


def contributed_models(path):
    """What contributed.py wrote, as (model id, version, function). Other people's code made it, so trust only the numbers."""
    from nocap.cbb import community

    if not path.exists():
        return []
    table, found = pd.read_csv(path), []
    for card in filter(None, map(community.card, community.names())):
        answers = table[table["model"] == card["id"]].drop_duplicates("game_id").set_index("game_id")[["p", "low", "high"]]
        if len(answers):
            found.append((card["id"], card["version"],
                          lambda games, answers=answers: community.checked(answers.loc[games["id"]].to_numpy(), games)))
    return found


if __name__ == "__main__":
    main(*sys.argv[1:])
