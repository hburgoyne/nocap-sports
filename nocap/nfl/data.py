"""Download and read NFL results, injuries, and quarterbacks.

Data from nflverse (https://github.com/nflverse), shared under CC BY 4.0. No key
is needed. Seasons are named for the year they start, as in the NFL.
"""

import http.client
import json
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

from nocap.engine import schedule
from nocap.nfl.players import Players
from nocap.nfl.teams import TEAMS

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "nfl"
URL = "https://github.com/nflverse/nflverse-data/releases/download"
FIRST_SEASON = 1999
FILES = {  # our name for each yearly file: where it is, and its first season
    "stats": ("stats_player/stats_player_week_{}.csv", 1999),
    "injuries": ("injuries/injuries_{}.csv", 2009),
    "snaps": ("snap_counts/snap_counts_{}.csv", 2013),
    "rosters": ("weekly_rosters/roster_weekly_{}.csv", 2013),
}
COPIES = RAW.parent / "nfl-copies.json"  # files that came from our archive today, and when each was saved
NAMES = {"games": "schedule and scores", "stats": "quarterback stats", "injuries": "injury reports",
         "snaps": "snap counts", "rosters": "reserve lists", "depth": "depth charts"}
MOVED = {"OAK": "LV", "SD": "LAC", "STL": "LA"}  # one team, whatever its city


def _fetch(source, path):
    """Save one file, unless it is already here."""
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    with urllib.request.urlopen(f"{URL}/{source}", timeout=300) as response, partial.open("wb") as file:
        shutil.copyfileobj(response, file)
    partial.rename(path)


def download(season, tries=3):
    """Fetch every file the ratings need. Returns the ones that would not come, instead of stopping."""
    wanted = {"games.csv": "schedules/games.csv", f"depth-{season}.csv": f"depth_charts/depth_charts_{season}.csv"}
    for name, (source, first) in FILES.items():
        wanted |= {f"{name}-{s}.csv": source.format(s) for s in range(first, season + 1)}
    failed = []
    for name, source in wanted.items():
        for attempt in range(tries):
            try:
                _fetch(source, RAW / name)
                break
            except (OSError, http.client.HTTPException) as error:
                if getattr(error, "code", None) == 404 or attempt == tries - 1:
                    failed.append(name)
                    break
                time.sleep(10)
    return failed


def old_inputs(season, now):
    """The inputs that are behind, and how recent each one is."""
    old = {}
    copies = json.loads(COPIES.read_text()) if COPIES.exists() else {}
    for file, saved in copies.items():
        name, _, year = file.removesuffix(".csv").partition("-")
        if year in ("", str(season)):  # past seasons no longer change
            old[NAMES[name]] = saved[:10]

    # A file can also arrive on time with nothing new in it.
    games = read_schedule(season)
    settled = games[pd.to_datetime(games["startDate"], utc=True) < now - pd.Timedelta(days=3)]
    if len(settled):
        for name in FILES:
            path = RAW / f"{name}-{season}.csv"
            week = pd.read_csv(path, usecols=["week"])["week"].max() if path.exists() else 0
            if not week >= settled["week"].max():
                old.setdefault(NAMES[name], f"in week {week:.0f}" if week > 0 else "before this season")
        # One team's roster can be missing while the others' are there.
        if NAMES["rosters"] not in old and (RAW / f"rosters-{season}.csv").exists():
            listed = table("rosters", [season], ["week", "team"]).groupby("team")["week"].max()
            played = pd.concat([settled.set_index(f"{side}TeamId")["week"] for side in ("home", "away")]).groupby(level=0).max()
            for team in played.index[~(listed.reindex(played.index) >= played)]:
                week = listed.get(team, 0)
                old[f"reserve list of the {TEAMS[team]}"] = f"in week {week:.0f}" if week else "before this season"
    charted = pd.to_datetime(pd.read_csv(RAW / f"depth-{season}.csv", usecols=["dt"])["dt"], utc=True).max()
    if now - charted > pd.Timedelta(days=7):
        old.setdefault(NAMES["depth"], f"{charted:%Y-%m-%d}")
    return old


def table(name, seasons, columns):
    """One of FILES, for every season it covers."""
    source, first = FILES[name]
    parts = []
    for season in seasons:
        if season < first:
            continue
        path = RAW / f"{name}-{season}.csv"
        try:
            _fetch(source.format(season), path)
        except urllib.error.HTTPError as error:
            if error.code != 404 or season != max(seasons):
                raise
            continue  # not published until the season starts
        parts.append(pd.read_csv(path, usecols=columns, low_memory=False).assign(season=season))
    found = pd.concat(parts) if parts else pd.DataFrame(columns=[*columns, "season"])
    return found.assign(team=found["team"].replace(MOVED))


def all_games():
    """nflverse's list of games since 1999, played or not."""
    _fetch("schedules/games.csv", RAW / "games.csv")
    games = pd.read_csv(RAW / "games.csv", low_memory=False)
    for side in ("home", "away"):
        games[side] = games[f"{side}_team"].replace(MOVED)
    return games


def read_schedule(season):
    """Every game of a season, played or not, in the columns that nocap/engine/schedule.py describes."""
    games = all_games()
    games = games[games["season"] == season]
    starts = pd.to_datetime(games["gameday"] + " " + games["gametime"].fillna("13:00")).dt.tz_localize("America/New_York")
    return pd.DataFrame({
        "id": games["game_id"],
        "week": games["week"],
        "startDate": starts.dt.tz_convert("UTC").dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "startTimeTbd": games["gametime"].isna(),
        "status": games["result"].notna().map({True: "final", False: "scheduled"}),
        "seasonType": (games["game_type"] == "REG").map({True: "regular", False: "postseason"}),
        "neutralSite": games["location"] != "Home",
        **{f"{side}{column}": value for side in ("home", "away") for column, value in {
            "Team": games[side].map(TEAMS), "TeamId": games[side], "Conference": "NFL",
            "Points": games[f"{side}_score"], "QuarterbackId": games[f"{side}_qb_id"],
        }.items()},
    })


def load(seasons, **options):
    """Finished games, the league each season, and no roster facts.

    `home_news` and `away_news` hold what each team's quarterback and missing
    players were worth before each game. `options` change how that is measured.
    """
    games, conferences, _ = results(seasons)
    return games.join(Players(table, seasons, **options).history(games)), conferences, {}


def results(seasons):
    schedules = {s: read_schedule(s) for s in seasons}
    games = pd.concat([
        schedule.finished(schedules[s], s).join(schedules[s][["id", "week", "homeQuarterbackId", "awayQuarterbackId"]])
        for s in seasons
    ]).reset_index(drop=True)
    return games, {s: dict.fromkeys(schedule.teams(schedules[s]), "NFL") for s in seasons}, {}


def team_facts(season, now):
    """What the ratings file says about each team's quarterback and missing players, for its next game.

    `later` says the same without this week's injury report, for any game after that one.
    """
    seasons = range(FIRST_SEASON, season + 1)
    players = Players(table, seasons)
    players.history(results(seasons)[0])
    listed = read_schedule(season)
    soon = listed[pd.to_datetime(listed["startDate"], utc=True) > now].sort_values("startDate")
    facts, chart = {}, depth_chart(season)
    for team in schedule.teams(listed):
        ahead = soon[(soon["homeTeamId"] == team) | (soon["awayTeamId"] == team)]
        facts[team] = players.today(team, season, None, chart)
        if len(ahead):
            starts = pd.Timestamp(ahead["startDate"].iloc[0]).tz_convert("America/New_York")
            facts[team] = {**players.today(team, season, int(ahead["week"].iloc[0]), chart),
                           "next_game": f"{starts:%Y-%m-%d}", "later": facts[team]}
    return facts


def depth_chart(season):
    """Every team's quarterbacks, first choice first, from its latest depth chart."""
    path = RAW / f"depth-{season}.csv"
    _fetch(f"depth_charts/depth_charts_{season}.csv", path)
    chart = pd.read_csv(path, usecols=["dt", "team", "player_name", "gsis_id", "pos_abb", "pos_rank"], low_memory=False)
    chart = chart[chart["dt"] == chart.groupby("team")["dt"].transform("max")]
    chart = chart[(chart["pos_abb"] == "QB") & chart["gsis_id"].notna()].sort_values("pos_rank")
    chart = chart.assign(team=chart["team"].replace(MOVED)).drop_duplicates(["team", "gsis_id"])
    return {team: list(zip(part["gsis_id"], part["player_name"])) for team, part in chart.groupby("team")}
