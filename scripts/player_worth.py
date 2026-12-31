"""Work out what each NBA player is worth, for the live model.

    python scripts/player_worth.py            # from the player stats on this machine
    python scripts/player_worth.py --refresh  # first download this season's again. Needs a paid data plan

The "NBA player worth" workflow runs this on the stats in our archive. Commit the
file it prints. Our test found that monthly stats do nearly as well as daily ones,
and yearly ones about two thirds as well.
"""

import argparse
import json
from datetime import datetime, timezone

from league import iso

from nocap.catalog import MODELS_DIR, current_season, slug
from nocap.engine import schedule
from nocap.nba import data, players

SEASONS = 6  # enough for every career that matters: older games have faded


def main(refresh):
    season = current_season("nba", datetime.now(timezone.utc))
    seasons = range(season - SEASONS + 1, season + 1)
    if refresh:
        for name in (f"{season}.json", f"{season}-stats.json", "players.json", "injuries-today.json"):
            (data.RAW / name).unlink(missing_ok=True)
        players.download(seasons)
    games, _, _ = data.load(seasons)
    counted = {row["game"] for row in json.loads((data.RAW / f"{season}-stats.json").read_text())}
    games = games[(games["season"] < season) | games["id"].isin(counted)].reset_index(drop=True)
    names = {p["id"]: f"{p['first_name']} {p['last_name']}".strip() for p in json.loads((data.RAW / "players.json").read_text())}
    teams = {team: slug(about["name"]) for s in seasons for team, about in schedule.teams(data.read_schedule(s)).items()}
    rows = ",\n".join(json.dumps(row, ensure_ascii=False) for row in players.table(games, names, teams))
    text = f'{{"through": "{iso(int(games["date"].max()))}", "players": [\n{rows}\n]}}\n'
    (MODELS_DIR / "nba-team-ratings" / "players.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true")
    main(parser.parse_args().refresh)
