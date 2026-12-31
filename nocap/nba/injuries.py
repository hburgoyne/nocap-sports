"""Who is out of each NBA team's next games, from the source's current injury list.

The daily job adds this to the published ratings. A prediction then uses it unless
the caller says who is out.
"""

import json
from datetime import date, timedelta

from nocap import balldontlie
from nocap.catalog import EASTERN, slug
from nocap.nba import data

OUT = {"out", "doubtful"}
UNSURE = {"day-to-day", "questionable"}  # may play, so named but not counted


def download(now):
    """Today's list, as (player's name, the source's team id, status, day he may return, if given)."""
    rows, day = balldontlie.fetch_all("v1/player_injuries"), now.astimezone(EASTERN).date()
    data.RAW.mkdir(parents=True, exist_ok=True)
    (data.RAW / "injuries-today.json").write_text(json.dumps(rows))
    return [(f"{r['player']['first_name']} {r['player']['last_name']}".strip(), r["player"]["team_id"],
             _status(r, day), r["return_date"]) for r in rows]


def _status(row, day):
    """The source's status. It leaves some players "Day-To-Day" once their team rules them out of the next game."""
    status, back = (row["status"] or "").lower(), row["return_date"] or ""
    ruled_out = "has been ruled out for" in (row["description"] or "").lower() and back[:10] > day.isoformat()
    return "out" if status == "day-to-day" and ruled_out else status


def team_facts(rows, players, games, teams, before, now):
    """Each team's regulars who are out or may be, by the source's team id.

    rows: from `download`. players: our file of what each player is worth.
    games: finished games. teams: each team's name, by id. before: yesterday's published
    ratings, which say how many games in a row each player had missed by then.
    """
    today = now.astimezone(EASTERN).date()
    known = {(slug(p["name"]), p["team"]): p for p in players["players"] if p["points"] > 0}
    earlier = {(slug(p["name"]), team["id"]): p["missed"] for team in before.get("teams", ()) for p in team.get("out", ())}
    # Yesterday's count is newer than our player stats, but only if yesterday had a list.
    use_earlier = "injuries_checked" in before and before["results_through"] > players["through"]
    facts = {team: {"out": []} for team in teams}
    for name, team, status, back in rows:
        if team not in facts or status not in OUT | UNSURE:
            continue
        us = slug(teams[team]["name"])
        # Someone who has never played for this team is not in its rating, so his absence changes nothing.
        if not (p := known.get((slug(name), us))):
            continue
        since = before["results_through"] if use_earlier else players["through"]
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
    """The players in one team's published `out` who should miss a game on this day, and those who might."""
    away = [p for p in team.get("out", ()) if day < date.fromisoformat(p["until"]) and p["missed"] < adjusted]
    return [p for p in away if p["sure"]], [p for p in away if not p["sure"]]
