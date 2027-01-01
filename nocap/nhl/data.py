"""Download and read NHL results and shots on goal.

Data from BALLDONTLIE. See nocap/balldontlie.py for its terms. NHL games need a paid plan there.
Puck API fills in what it is missing, and can replace it. If neither has a result for a game
that is over, the score comes from The Odds API, without shots.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from nocap import balldontlie, oddsapi, puckapi
from nocap.catalog import current_season, slug
from nocap.engine import backup, schedule

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "nhl"
BACKUP = RAW / "backup-scores.json"  # every final score The Odds API has given us
COPIES = RAW.parent / "nhl-copies.json"  # when our own copy was saved, if it stands in for the main source today
FIRST_SEASON = 2010  # seasons are named for the year they end
EARLIEST = 2001  # the first season we ask the source for
# A team that moved or changed its name keeps one history, under today's name.
MOVED = {
    "Atlanta Thrashers": "Winnipeg Jets", "Phoenix Coyotes": "Utah Mammoth", "Arizona Coyotes": "Utah Mammoth",
    "Utah Hockey Club": "Utah Mammoth",
    "Montreal Canadiens": "Montréal Canadiens",  # the sources spell it differently
}
NO_SCORE = "no usable score"  # the status of a game that is over, if its score is missing or tied
SHOTS = 0.4  # how much of what we learn from a game is shots on goal, and the rest is goals
GOALS_PER_SHOT = 0.09


def download(seasons):
    """Fetch any seasons that are not already saved on this machine."""
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{season}.json"
        if not path.exists():
            path.write_text(json.dumps(balldontlie.fetch_season("nhl/v1/games", season - 1)))


def refresh(season, now, new_file=False):
    """Fetch this season again from every source. Returns the names of those that answered.

    `new_file` says that the scores The Odds API gave us before could not be read. Today's
    then go in a file of their own, because a short file must not replace the long one.
    """
    answered = set()
    if new_file:
        BACKUP.with_stem(f"{BACKUP.stem}-{now:%Y-%m-%dT%H%M}").write_text("{}")
    for name, source in {"The Odds API": _odds_scores, "Puck API": _puck, "BALLDONTLIE": _balldontlie}.items():
        try:
            source(season, now)
            answered.add(name)
        except Exception as error:  # one broken source must not stop the others. Name only the kind of error: the message can hold the key
            print(f"::warning::{name} did not answer: {type(error).__name__}")
    return answered


def _odds_scores(season, now):
    scores = oddsapi.final_scores("nhl")  # first, so that a failure leaves the file alone
    path = BACKUP.with_stem(f"{BACKUP.stem}-{now:%Y-%m-%dT%H%M}")
    path = path if path.exists() else BACKUP
    path.write_text(json.dumps(_saved(path, {}) | scores))


def odds_scores():
    """Every final score The Odds API has given us."""
    return {i: score for path in sorted(RAW.glob(f"{BACKUP.stem}*.json")) for i, score in json.loads(path.read_text()).items() if _decided(score)}


def _decided(score):
    """No NHL game has ended in a tie since 2004, so a tied final is a mistake, or a score from before overtime."""
    return None not in (score["home_points"], score["away_points"]) and score["home_points"] != score["away_points"]


def _balldontlie(season, now):
    games = balldontlie.fetch_season("nhl/v1/games", season - 1)
    if not games:
        raise ValueError("an empty season")
    (RAW / f"{season}.json").write_text(json.dumps(games))


def _puck(season, now):
    """Keep its games and their shots in one file, and everything else it has in files that only the archive reads."""
    path = RAW / f"{season}-puck.json"
    kept = _saved(path, {"games": {}, "shots": {}})
    today = pd.Timestamp(now).tz_convert("America/New_York")
    if kept["games"]:  # a list costs the same for a month as for a day. A season takes three
        first, last = (f"{today + pd.Timedelta(days=days):%Y-%m-%d}" for days in (-10, 21))
        games = puckapi.games(date_from=first, date_to=last)
        # A game that was moved out of these days is not in the answer, so it must not stay here either.
        kept["games"] = {i: g for i, g in kept["games"].items() if not first <= g["gameDate"][:10] <= last}
    else:
        games = puckapi.games(season=f"{season - 1}{season}")
    kept["games"] |= {g["id"]: g for g in games}
    path.write_text(json.dumps(kept))

    recent = f"{today - pd.Timedelta(days=3):%Y-%m-%d}"  # the league corrects shot counts, so ask again for a few days
    over = [i for i, g in kept["games"].items() if puckapi.STATES.get(g["gameState"]) == "final"
            and (i not in kept["shots"] or g["gameDate"][:10] >= recent)]
    if boxes := puckapi.box_scores(over):
        (RAW / f"{season}-puck-boxes-{now:%Y-%m-%dT%H%M}.json").write_text(json.dumps(boxes))
        teams = {i: box["box_score"]["teams"] for i, box in boxes.items()}
        kept["shots"] |= {i: [t["home"]["shots"], t["away"]["shots"]] for i, t in teams.items()}
        path.write_text(json.dumps(kept))
    (RAW / f"{season}-puck-injuries-{today:%Y-%m-%d}.json").write_text(json.dumps(puckapi.injuries()))


def use_puck(season):
    """Write the season's file from Puck API instead. Games keep the ids that our last copy gave them, so the live record can score them."""
    path, kept = RAW / f"{season}.json", _saved(RAW / f"{season}-puck.json", None)
    ids = {puckapi.key(game): game["id"] for game in _saved(path, [])}
    games = [puckapi.same_shape(game, kept["shots"].get(i)) for i, game in kept["games"].items()]
    path.write_text(json.dumps([game | {"id": ids.get(puckapi.key(game), game["id"])} for game in games]))


def _saved(path, otherwise):
    return json.loads(path.read_text()) if path.exists() else otherwise


def old_inputs(season, now):
    """Shots on goal, and how recent they are, if we know only the scores of more than last night's games.

    An old game that never gets its shots does not count once a later game has them,
    because that shows the source is working again.
    """
    games = read_schedule(season)
    starts = pd.to_datetime(games["startDate"], utc=True)
    known = starts[(games["status"] == "final") & ~games["backup"]]
    late = games["backup"] & (starts < now - pd.Timedelta(hours=36)) & ~(starts <= known.max())
    if not late.any() and not COPIES.exists():
        return {}
    return {"shots on goal": f"{known.max().tz_convert('America/New_York'):%Y-%m-%d}" if len(known) else "before this season"}


def download_everything():
    """Every season of games the source has, then its players, standings, and box scores, which take hours.

    Our model reads only the games. The rest is kept for later ideas, while we have the plan.
    """
    RAW.mkdir(parents=True, exist_ok=True)

    def keep(name, path, query=()):
        file = RAW / name
        if not file.exists() and (rows := balldontlie.fetch_all(path, query)):
            file.write_text(json.dumps(rows))
            print(f"{name}: {len(rows):,} rows", flush=True)

    seasons = range(EARLIEST, current_season("nhl", datetime.now(timezone.utc)) + 1)
    for season in seasons:
        keep(f"{season}.json", "nhl/v1/games", {"seasons[]": season - 1})
    if os.environ.get("GAMES_ONLY") == "true":
        return
    keep("teams.json", "nhl/v1/teams")
    keep("players.json", "nhl/v1/players")
    for season in seasons:
        keep(f"{season}-standings.json", "nhl/v1/standings", {"season": season - 1})
    for season in reversed(seasons):
        if (RAW / f"{season}.json").exists():
            keep(f"{season}-box-scores.json", "nhl/v1/box_scores", {"season": season - 1})


def read_schedule(season):
    """Every game of a season, played or not, in the columns that nocap/engine/schedule.py describes, and shots."""
    rows = []
    for game in json.loads((RAW / f"{season}.json").read_text()):
        home, away = (MOVED.get(game[side]["full_name"], game[side]["full_name"]) for side in ("home_team", "away_team"))
        start = game.get("start_time_utc")
        rows.append({
            "id": game["id"],
            "startDate": start or f"{game['game_date']}T17:00:00.000Z",  # noon Eastern when only the day is known
            "startTimeTbd": not start,
            "status": game["status_state"],
            "seasonType": "postseason" if game["postseason"] else "regular",
            "venue": game.get("venue"),
            "homeTeam": home, "homeTeamId": home, "homeConference": "NHL",
            "awayTeam": away, "awayTeamId": away, "awayConference": "NHL",
            "homePoints": game["home_score"], "awayPoints": game["away_score"],
            "homeShots": game.get("home_sog"), "awayShots": game.get("away_sog"), "periods": game.get("period"),
        })
    games = pd.DataFrame(rows)
    games = games.assign(neutralSite=_neutral(games, season))
    usable = games["homePoints"].notna() & games["awayPoints"].notna() & (games["homePoints"] != games["awayPoints"])
    games.loc[(games["status"] == "final") & ~usable, "status"] = NO_SCORE  # so that a backup can settle it. See _decided
    for scores in (puck_scores(season), odds_scores()):
        games = backup.fill(games, scores, datetime.now(timezone.utc))
    return games


def puck_scores(season):
    """Puck API's final scores and shots, as nocap/engine/backup.py wants them."""
    kept = _saved(RAW / f"{season}-puck.json", {"games": {}, "shots": {}})
    found = {i: {"start": g["startTime"], "home": slug(MOVED.get(g["homeTeamName"], g["homeTeamName"])),
                 "away": slug(MOVED.get(g["awayTeamName"], g["awayTeamName"])), "home_points": g["homeScore"],
                 "away_points": g["awayScore"], "shots": kept["shots"].get(i)}
             for i, g in kept["games"].items() if puckapi.STATES.get(g["gameState"]) == "final"}
    return {i: score for i, score in found.items() if _decided(score)}


def _neutral(games, season):
    """The source does not mark neutral sites. They are arenas that host three games or fewer all season, and the 2020 bubble."""
    hosted = games.groupby("venue")["id"].transform("size")
    rare = (hosted <= 3) & (games["seasonType"] == "regular")
    return rare | ((season == 2020) & (games["startDate"] >= "2020-07-01"))


def learned(games, size=SHOTS):
    """The margin that ratings learn from: goals, blended with shots, which are less down to luck."""
    shots = pd.to_numeric(games["homeShots"]) - pd.to_numeric(games["awayShots"])
    goals = games["margin"].astype(float)
    return ((1 - size) * goals + size * GOALS_PER_SHOT * shots).fillna(goals)


def load(seasons):
    """Finished games, the league each season, and no roster facts."""
    download(seasons)
    schedules = {s: read_schedule(s) for s in seasons}
    games = pd.concat([
        schedule.finished(schedules[s], s).join(schedules[s][["id", "homeShots", "awayShots", "periods"]]) for s in seasons
    ]).reset_index(drop=True)
    games["learn"] = learned(games)
    return games, {s: dict.fromkeys(schedule.teams(schedules[s]), "NHL") for s in seasons}, {}
