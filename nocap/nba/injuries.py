"""Who is out of each NBA team's next games, from a current injury list.

The daily and pregame jobs save this privately, apart from the published ratings. A
prediction on the live server uses it unless the caller says who is out. Anyone else's
copy of this code has no list, and says so.
"""

import json
import os
import sys
import time
import urllib.request
from datetime import date, timedelta

from nocap import balldontlie, feedback
from nocap.catalog import EASTERN, slug

OUT = {"out", "doubtful"}
UNSURE = {"day-to-day", "questionable"}  # may play, so named but not counted
NAME = "nba-injuries"  # of our list, in the table that supabase/migrations describes
READ = feedback.URL.replace("feedback", "rpc/read_live_input")
_saved = {"list": {}, "until": 0.0}


def current():
    """Our list, for the live server, downloaded at most once an hour. Without NOCAP_LIVE_KEY there is none."""
    if (key := os.environ.get("NOCAP_LIVE_KEY")) and time.monotonic() >= _saved["until"]:
        request = urllib.request.Request(READ, data=json.dumps({"name": NAME, "key": key}).encode(),
                                         headers={"apikey": feedback.KEY, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                _saved.update(list=json.load(response) or {}, until=time.monotonic() + 3600)
        except Exception as error:  # a prediction without it still helps. Keep the last one, and ask again in a minute
            print(f"no injury list: {type(error).__name__} {getattr(error, 'code', '')}", file=sys.stderr)
            _saved["until"] = time.monotonic() + 60
    return _saved["list"]


def listing(out, through, now):
    """Our list as we save it. out: each team's players, by the team's name as an id, or None if no source answered.

    through: the last day whose games are in each player's `missed`.
    """
    return {"checked_at": now.isoformat(timespec="seconds"), **({} if out is None else {"through": through, "out": out})}


def join(ratings, listed):
    """The ratings with our list in them, as predictions and the next list need it."""
    if "out" not in listed:
        return ratings
    return {**ratings, "injuries_checked": listed["checked_at"], "injuries_through": listed["through"],
            "teams": [{**team, "out": listed["out"].get(team["id"], [])} for team in ratings["teams"]]}


def current_file():
    """Where the jobs keep our list while they run. The archive saves it too."""
    from nocap.nba import data  # it needs pandas, which the hosted server does not have

    return data.RAW / "injuries-current.json"


def read_current():
    path = current_file()
    return json.loads(path.read_text()) if path.exists() else {}


def write_current(listed):
    _save("injuries-current.json", listed)


def from_balldontlie(day, names):
    """Needs a paid plan, in BALLDONTLIE_API_KEY."""
    rows = balldontlie.fetch_all("v1/player_injuries")
    _save("injuries-today.json", rows)
    return [(f"{r['player']['first_name']} {r['player']['last_name']}".strip(), slug(names[r["player"]["team_id"]]["name"]),
             _status(r["status"], r["description"], r["return_date"], day), r["return_date"]) for r in rows if r["player"]["team_id"] in names]


def from_dunkapi(day, names):
    """Needs a key, in DUNK_API_KEY. The free plan allows about 250 lists a month."""
    from nocap.nba.predictor import LEAGUE

    found = _ask("https://mcp.dunkapi.com/v1/get_injuries", {"x-api-key": os.environ["DUNK_API_KEY"], "Content-Type": "application/json"}, b"{}")
    _save("injuries-dunkapi.json", found)
    if found["date"] < (day - timedelta(days=1)).isoformat():
        raise ValueError("The list is old.")
    ids = {slug(team["name"]): team["name"] for team in names.values()}
    return [(r["name"], LEAGUE.find_team(r["team"], ids), (r["status"] or "").lower(), r.get("return_date"))
            for r in found["injuries"]]


def from_realtime_sports(day, names):
    """Needs a key, in REALTIMESPORTS_API_KEY. The free plan allows 125 lists a month."""
    from nocap.nba.predictor import LEAGUE

    found = _ask("https://www.realtimesportsapi.com/api/v1/sports/basketball/leagues/nba/injuries",
                 {"Authorization": f"Bearer {os.environ['REALTIMESPORTS_API_KEY']}"})
    _save("injuries-realtime-sports.json", found)
    latest = {}  # a player can have more than one record
    for r in sorted(found["injuries"], key=lambda r: r["date"]):
        latest[r["athlete"]["displayName"]] = r
    if max(r["date"] for r in latest.values())[:10] < (day - timedelta(days=1)).isoformat():
        raise ValueError("The list is old.")
    ids = {slug(team["name"]): team["name"] for team in names.values()}
    return [(name, LEAGUE.find_team(r["team"]["displayName"], ids), _status(r["status"], r["shortComment"], r["returnDate"], day), r["returnDate"])
            for name, r in latest.items()]


# In the order we try them.
SOURCES = {"BALLDONTLIE": from_balldontlie, "DunkAPI": from_dunkapi, "Realtime Sports API": from_realtime_sports}


def download(now, names):
    """Today's list, as (player's name, team, status, day he may return, if given), and which source gave it.

    names: each team's name, by BALLDONTLIE's id.
    """
    for source, read in SOURCES.items():
        try:
            if rows := read(now.astimezone(EASTERN).date(), names):
                # The archive keeps every source's latest list, so note which one counted.
                _save("injuries-used.json", {"source": source, "checked": now.isoformat(timespec="seconds")})
                return rows, source
            print(f"::warning::{source} has an empty injury list.")
        except Exception as error:  # try the next one. Name the kind of error only, because this log is public
            print(f"::warning::No injury list from {source}: {type(error).__name__}")
    return None, None


def lineups(day, names):
    """Today's announced starters and inactive players, by team: {team: (starters, inactive)}.

    Starters count only once they are confirmed, which we first see 25 to 15 minutes
    before the start. Inactive players are named earlier. Needs DUNK_API_KEY, like `from_dunkapi`.
    """
    from nocap.nba.predictor import LEAGUE

    found = _ask("https://mcp.dunkapi.com/v1/get_starting_lineups", {"x-api-key": os.environ["DUNK_API_KEY"], "Content-Type": "application/json"},
                 json.dumps({"date": day.isoformat()}).encode())
    _save("lineups-today.json", found)
    ids = {slug(team["name"]): team["name"] for team in names.values()}
    return {LEAGUE.find_team(side["team"], ids): ([p["name"] for p in side["starters"] if side["lineup_status"].lower() == "confirmed"], [p["name"] for p in side["inactive"]])
            for game in found["games"] for side in game["teams"]}


def with_lineups(rows, announced, day):
    """The injury list, corrected by the lineups: starters play, and inactive players do not."""
    starts = {(slug(name), team) for team, (starters, _) in announced.items() for name in starters}
    sits = {(slug(name), team): name for team, (_, inactive) in announced.items() for name in inactive}
    kept = [row for row in rows if (slug(row[0]), row[1]) not in starts | sits.keys()]
    back = {(slug(name), team): back for name, team, _, back in rows}
    return kept + [(name, team, "out", back.get((player, team)) or (day + timedelta(days=1)).isoformat())
                   for (player, team), name in sits.items()]


def _ask(url, headers, body=None):
    request = urllib.request.Request(url, data=body, headers={**headers, "User-Agent": "nocap-sports"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)["data"]


def _save(name, value):
    from nocap.nba import data  # it needs pandas, which the hosted server does not have

    data.RAW.mkdir(parents=True, exist_ok=True)
    (data.RAW / name).write_text(json.dumps(value))


def _status(status, description, back, day):
    """Two sources leave some players "Day-To-Day" once their team rules them out of the next game."""
    status = (status or "").lower()
    ruled_out = "has been ruled out for" in (description or "").lower() and (back or "")[:10] > day.isoformat()
    return "out" if status == "day-to-day" and ruled_out else status


def team_facts(rows, players, games, teams, before, now):
    """Each team's regulars who are out or may be, by the source's team id.

    rows: from `download`. players: our file of what each player is worth.
    games: finished games. teams: each team's name, by id. before: the ratings joined
    with our last list, which says how many games in a row each player had missed by then.
    """
    today = now.astimezone(EASTERN).date()
    known = {(slug(p["name"]), p["team"]): p for p in players["players"] if p["points"] > 0}
    earlier = {(slug(p["name"]), team["id"]): p["missed"] for team in before.get("teams", ()) for p in team.get("out", ())}
    # Yesterday's count is newer than our player stats, but only if yesterday had a list.
    counted = before.get("injuries_through", before.get("results_through"))
    use_earlier = "injuries_checked" in before and counted > players["through"]
    facts = {team: {"out": []} for team in teams}
    ids = {slug(about["name"]): team for team, about in teams.items()}
    for name, us, status, back in rows:
        if us not in ids or status not in OUT | UNSURE:
            continue
        team = ids[us]
        # Someone who has never played for this team is not in its rating, so his absence changes nothing.
        if not (p := known.get((slug(name), us))):
            continue
        since = counted if use_earlier else players["through"]
        later = _played(games, team, since) if status in OUT else 0
        if use_earlier:
            missed = earlier[slug(name), us] + later if (slug(name), us) in earlier else 0
        else:
            missed = p["missed"] + later if p["missed"] else 0
        back = date.fromisoformat(back[:10]) if back else today + timedelta(days=7)  # with no day given, look again within a week
        until = max(back, today + timedelta(days=1))
        facts[team]["out"].append({
            "name": p["name"], "points": p["points"], "missed": missed, "sure": status in OUT, "until": until.isoformat(),
        })
    return facts


def _played(games, team, after):
    """How many games a team has finished since a day."""
    after = int(after.replace("-", ""))
    return int(((games["date"] > after) & ((games["home"] == team) | (games["away"] == team))).sum())


def on(team, day, adjusted):
    """The players in one team's `out` who should miss a game on this day, and those who might."""
    away = [p for p in team.get("out", ()) if day < date.fromisoformat(p["until"]) and p["missed"] < adjusted]
    return [p for p in away if p["sure"]], [p for p in away if not p["sure"]]
