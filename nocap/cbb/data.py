"""Download and read men's college basketball results.

Data provided by CollegeBasketballData.com. Its terms allow models and
predictions built from the data, but not republishing the data itself, so raw
files stay out of this repo. Get a free key at https://collegebasketballdata.com/key
and set it as CBBD_API_KEY.
"""

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

from nocap.catalog import slug

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "cbb"
URL = "https://api.collegebasketballdata.com"
MOST_ROWS = 3000  # the API silently stops here
FIRST_SEASON = 2005  # seasons are named for the year they end


def _get(path, **query):
    request = urllib.request.Request(
        f"{URL}/{path}?{urllib.parse.urlencode(query)}",
        headers={"Authorization": f"Bearer {os.environ['CBBD_API_KEY']}", "User-Agent": "nocap-sports"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def _fetch(start, end):
    games = _get("games", startDateRange=start, endDateRange=end)
    if len(games) >= MOST_ROWS:
        raise ValueError(f"{start} to {end} has more games than one request can return.")
    return games


def fetch_season(season):
    """Every game of one season, a month at a time. Costs six API calls."""
    months = [(season - 1, 11), (season - 1, 12), *((season, m) for m in range(1, 5))]
    ends = [*months[1:], (season, 5)]
    games = {}
    for (y, m), (next_y, next_m) in zip(months, ends):
        for game in _fetch(f"{y}-{m:02d}-01T00:00:00Z", f"{next_y}-{next_m:02d}-01T00:00:00Z"):
            games[game["id"]] = game
    return list(games.values())


def download(seasons):
    """Fetch any seasons that are not already saved on this machine.

    Minutes for the last season are left out. Only the season after it needs them.
    """
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{season}.json"
        if not path.exists():
            path.write_text(json.dumps(fetch_season(season)))
        wanted = [("rosters", "teams/roster"), ("minutes", "stats/player/season")]
        for name, source in wanted[: 1 if season == seasons[-1] else 2]:
            path = RAW / f"{season}-{name}.json"
            if not path.exists():
                path.write_text(json.dumps(_get(source, season=season)))


def rosters(season, teams, quality=lambda row: row.get("netRating")):
    """What is known about each Division I team's players before a season.

    `back` is the share of last season's minutes played by players still here.
    `from` maps other schools to the minutes their players bring, where 1 is a
    full team's worth. `skill_back` and `skill_new` add up how much better each
    player was than his teammates, in points per 100 possessions times that share.
    """
    minutes = json.loads((RAW / f"{season - 1}-minutes.json").read_text())
    listed = json.loads((RAW / f"{season}-rosters.json").read_text())
    here = {t["teamId"]: {p["id"] for p in t["players"]} for t in listed if t["players"]}
    total, level, last = {}, {}, {}
    for row in minutes:
        team, played = row["teamId"], row["minutes"] or 0
        if played:
            good = min(max(quality(row) or 0, -40), 40)  # a few minutes can give wild numbers
            total[team] = total.get(team, 0) + played
            level[team] = level.get(team, 0) + played * good
            last.setdefault(row["athleteId"], []).append((played, team, good))
    full = pd.Series([total[t] for t in teams if t in total]).median()
    facts = {}
    for team in teams:
        if team not in here or team not in total:
            continue
        fact = facts[team] = {"back": 0.0, "from": {}, "skill_back": 0.0, "skill_new": 0.0}
        for player in here[team] & last.keys():
            fact["back"] += sum(played for played, old, _ in last[player] if old == team) / total[team]
            played, old, good = max(last[player])
            share = played / full
            if old != team:
                fact["from"][old] = fact["from"].get(old, 0) + share
            fact["skill_back" if old == team else "skill_new"] += share * (good - level[old] / total[old])
    return facts


def current_season(today):
    return today.year + (today.month >= 7)


def read_schedule(season):
    """Every game of a season between two Division I teams, played or not."""
    games = pd.DataFrame(json.loads((RAW / f"{season}.json").read_text()))
    # Teams outside Division I have no conference here.
    return games[games["homeConference"].notna() & games["awayConference"].notna()]


def upcoming(season, now, days=7):
    """The next week's games in Eastern time, so that a prediction needs only two team names."""
    games = read_schedule(season)
    starts = pd.to_datetime(games["startDate"], utc=True)
    games = games.assign(starts=starts.dt.tz_convert("America/New_York"))
    soon = games[(games["status"] == "scheduled") & starts.between(now, now + pd.Timedelta(days=days))]
    return [
        {"home": slug(g["homeTeam"]), "away": slug(g["awayTeam"]), "starts_at": g["starts"].isoformat(),
         "neutral_site": bool(g["neutralSite"]), "time_set": not g["startTimeTbd"]}
        for g in soon.sort_values(["starts", "id"]).to_dict("records")
    ]


def read_teams(season):
    """Each Division I team's name and conference that season."""
    games = read_schedule(season)
    teams = {}
    for side in ("away", "home"):
        for team, name, conference in zip(
            games[f"{side}TeamId"], games[f"{side}Team"], games[f"{side}Conference"]
        ):
            teams[team] = {"name": name, "conference": conference}
    return teams


def describe(games, season):
    """What is known about each scheduled game before it starts. Dates are Eastern time."""
    eastern = pd.to_datetime(games["startDate"], utc=True).dt.tz_convert("America/New_York")
    return pd.DataFrame({
        "date": eastern.dt.strftime("%Y%m%d").astype(int),
        "day": eastern.dt.tz_localize(None).dt.normalize().sub(pd.Timestamp("2000-01-01")).dt.days,
        "season": season,
        "home": games["homeTeamId"], "away": games["awayTeamId"],
        "home_conference": games["homeConference"], "away_conference": games["awayConference"],
        "at_home": (~games["neutralSite"].astype(bool)).astype(int),
        "postseason": games["seasonType"] == "postseason",
    })


def read_season(season):
    """One row per finished game between two Division I teams, in date order."""
    games = read_schedule(season)
    # A tied score is an error in the data.
    games = games[(games["status"] == "final") & (games["homePoints"] != games["awayPoints"])]
    table = describe(games, season)
    table["home_points"] = games["homePoints"].astype(int)
    table["away_points"] = games["awayPoints"].astype(int)
    table["margin"] = table["home_points"] - table["away_points"]
    table["home_win"] = (table["margin"] > 0).astype(int)
    table = table.drop_duplicates(["date", "home", "away"])
    return table.sort_values(["date", "home"], kind="stable")


def load_games(seasons):
    download(seasons)
    return pd.concat([read_season(s) for s in seasons]).reset_index(drop=True)
