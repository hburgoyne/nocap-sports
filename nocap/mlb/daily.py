"""Keep the published ratings current during a season.

Final scores come from BALLDONTLIE. They move the teams from where last season's
box scores left them. Pitchers stay put until the next box scores arrive.
"""

import json
from pathlib import Path

import pandas as pd

from nocap import balldontlie
from nocap.catalog import slug
from nocap.engine import schedule
from nocap.mlb.models import CREDIT
from nocap.mlb.predictor import ABBREVIATIONS, RATINGS, TEAMS
from nocap.mlb.ratings import Ratings

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "mlb"
COLUMNS = ["id", "startDate", "startTimeTbd", "status", "seasonType", "neutralSite",
           *(f"{side}{name}" for side in ("home", "away") for name in ("Team", "TeamId", "Points"))]


def read_schedule(season):
    """The regular season's games, played or not, in the columns that nocap/engine/schedule.py describes."""
    path = RAW / f"{season}.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(balldontlie.fetch_season("mlb/v1/games", season)))
    rows = []
    for game in json.loads(path.read_text()):
        home, away = (_team(game[f"{side}_team"]["abbreviation"]) for side in ("home", "away"))
        if game["season_type"] != "regular" or home not in TEAMS or away not in TEAMS:
            continue
        rows.append({
            "id": game["id"], "startDate": game["date"], "startTimeTbd": False,
            "status": game["status_state"], "seasonType": "regular", "neutralSite": False,  # the source does not say
            "homeTeam": TEAMS[home], "homeTeamId": home, "homePoints": (game["home_team_data"] or {}).get("runs"),
            "awayTeam": TEAMS[away], "awayTeamId": away, "awayPoints": (game["away_team_data"] or {}).get("runs"),
        })
    return pd.DataFrame(rows, columns=COLUMNS)


def _team(short):
    return ABBREVIATIONS.get(short, short)


def current(saved, listed, season, now):
    """The saved ratings, moved by every final score so far this season."""
    if saved["season"] != season - 1:
        raise ValueError(f"Add the {season - 1} box scores first. See 'Every winter' in HANDOFF.md.")
    ratings, codes = Ratings.from_dict(saved), {slug(name): code for code, name in TEAMS.items()}
    ratings.start_season(season)
    done = listed[(listed["status"] == "final") & (listed["homePoints"] != listed["awayPoints"])].sort_values(["startDate", "id"])
    for game in done.itertuples():
        ratings.update_score({"home": game.homeTeamId, "away": game.awayTeamId,
                              "home_runs": game.homePoints, "away_runs": game.awayPoints})
    last = pd.to_datetime(done["startDate"], utc=True).max() if len(done) else None
    return {
        "credit": CREDIT,
        "updated_at": now.isoformat(timespec="seconds"),
        "results_through": f"{last.tz_convert('America/New_York'):%Y-%m-%d}" if len(done) else saved["results_through"],
        "missing_results": schedule.missing_results(listed, now),
        "upcoming": [{**game, "home": codes[game["home"]], "away": codes[game["away"]]}
                     for game in schedule.upcoming(listed, now)],
        **ratings.to_dict(keep_weight=0),
        "starter_names": saved["starter_names"],
    }


def publish(folder, model, season, now):
    listed = read_schedule(season)
    if not len(listed):
        return print("The schedule is not out yet.")
    folder.mkdir(exist_ok=True)
    found = current(json.loads(RATINGS.read_text()), listed, season, now)
    (folder / f"{model}.json").write_text(json.dumps(found, separators=(",", ":")))
    schedule.report(found)
    print(f"Ratings through {found['results_through']}, with {len(found['upcoming'])} games in the next week.")
