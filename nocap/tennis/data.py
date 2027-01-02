"""Download and read tennis matches: main draws since 2007, and qualifying since 2022.

Data from AcesAPI. See nocap/acesapi.py for its terms. Raw files stay out of this repo.
Each tour has one file for every past season, and one a month for what the daily job
adds, so that the archive does not save a whole season again each day.
"""

import functools
import json
from datetime import timedelta
from pathlib import Path

import pandas as pd

from nocap import acesapi
from nocap.catalog import slug

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "tennis"
FIRST_SEASON = 2007
FIRST_QUALIFYING = 2022  # the source has none before this
SLAMS = ("Australian Open", "Roland Garros", "French Open", "Wimbledon", "US Open")
SURFACE = {"carpet": "hard"}  # indoor carpet plays most like a hard court, and no tour event uses it now
THEIRS = ("win_prob", "sets_and_games", "sets")  # the source's own predictions, which we do not use, and detail we do not need
BACK, AHEAD = 20, 9  # days that a daily update covers. The source allows 30 in one call
NOBODY = ("tbd", "qualifier", "bye", "lucky loser")  # how names start where a draw still waits for a player
COPIES = "copies-{}.json"  # when our own copy was saved, if it stands in for the source today


def download(tour, seasons):
    """Fetch any seasons that are not already saved on this machine."""
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{tour}-{season}.json"
        if not path.exists():
            found = acesapi.matches(tour, season, "all" if season >= FIRST_QUALIFYING else "main")
            if not found:
                raise ValueError(f"The source listed no {tour} matches for {season}.")
            path.write_text(json.dumps(found))


def refresh(tour, now):
    """Fetch the last weeks and the next days again, and file each match under its season and month.

    The answer replaces what we had for those days: a match that is no longer listed is gone,
    unless it is over. If our copy is older than the days we ask for, its season comes again first.
    A match that may have begun before the time it is listed for now keeps a note of that (`earlier_start`).
    """
    first, last = (f"{now + timedelta(days=days):%Y-%m-%d}" for days in (-BACK, AHEAD))
    files = {path: json.loads(path.read_text()) for path in RAW.glob(f"{tour}-*-*.json")}
    fresh = acesapi.schedule(tour, first, last)
    if not fresh and now.month not in (11, 12):
        raise ValueError("an empty schedule")
    ids = {match["match_id"] for match in fresh}
    before = {key: match for matches in files.values() for match in matches for key in _keys(match)}
    for path, matches in files.items():
        files[path] = [m for m in matches if m["match_id"] not in ids and (m["status"] == "final" or not first <= m["match_date"] <= last)]
    for match in fresh:
        path = RAW / f"{tour}-{match['season']}-{match['match_date'][5:7]}.json"
        seen = next((before[key] for key in _keys(match) if key in before), None)
        begun = earlier_start(seen, match, f"{now:%Y-%m-%dT%H:%M:%S.000Z}")
        files.setdefault(path, []).append(
            {key: value for key, value in match.items() if key not in THEIRS} | ({"earlier_start": begun} if begun else {}))
    for path, matches in files.items():
        path.write_text(json.dumps(sorted(matches, key=lambda m: int(m["match_id"]))))
    names.cache_clear()


def _keys(match):
    """What makes a listed match the same one as before: its id, or its event and round, and always the same two players.

    A suspended match can come back under a new id, and an id can go to other players.
    """
    players = frozenset((match["player1_id"], match["player2_id"]))
    return [] if None in players else [(match["match_id"], players), (match["tournament_id"], match["round"], players)]


def earlier_start(seen, match, now):
    """The earliest time at which a match may have begun, if that is before the start it is listed for now.

    The source never says when play began, and a suspended match can be listed again for
    the next day. So once a listed start has passed, we assume that play began then. `seen`
    is the same match in our last copy. Times are text in one format, so they sort in order.
    """
    if seen is None:
        return None
    starts = [seen.get("earlier_start")]
    if seen["status"] != "final":
        if seen["starts_at"]:
            starts.append(seen["starts_at"])
        elif match["match_date"] > seen["match_date"]:  # moved from a day for which we never had a time
            starts.append(f"{seen['match_date']}T00:00:00.000Z")
    if match["status"] not in ("scheduled", "final"):  # under way
        starts.append(now)
    starts = [start for start in starts if start and start <= now]
    return min(starts) if starts and not (match["starts_at"] and match["starts_at"] <= min(starts)) else None


def raw(tour, season):
    """Every match of a season, once. If two files hold it, the version that the source updated last counts."""
    paths = [RAW / f"{tour}-{season}.json", *RAW.glob(f"{tour}-{season}-*.json")]
    found = [m for path in paths if path.exists() for m in json.loads(path.read_text())]
    return list({m["match_id"]: m for m in sorted(found, key=lambda m: m["updated_at"])}.values())


@functools.cache
def names(tour):
    """Each player's name, by the source's id. If two share a name, both get their id in it."""
    found = {}
    for season in range(FIRST_SEASON, 2100):
        for m in raw(tour, season):
            found |= {str(m["player1_id"]): m["player1"], str(m["player2_id"]): m["player2"]}
    shared = pd.Series(found, dtype=object).map(slug).duplicated(keep=False) if found else {}
    return {player: f"{name} ({player})" if shared[player] else name for player, name in found.items()}


COLUMNS = ["id", "season", "date", "starts_at", "earlier_start", "listed", "event", "event_id", "round", "main", "status", "outcome", "surface", "five",
           "a", "b", "a_sets", "b_sets", "a_games", "b_games", "winner"]


def read(tour, season):
    """Every match of one season, played or not, one row each.

    Dates are in universal time. A few rounds are dated before the ones that led to
    them, so `date` is moved to the latest date either player had reached in that event.
    """
    rows, reached = [], {}
    for m in sorted(raw(tour, season), key=lambda m: (m["round_order"] or 0, m["match_date"])):
        if any(m[f"player{i}_id"] is None or (m[f"player{i}"] or "tbd").lower().startswith(NOBODY) for i in (1, 2)):
            continue
        players, event, main = (str(m["player1_id"]), str(m["player2_id"])), m["tournament_id"], m["draw"] == "main"
        date = max(m["match_date"], *(reached.get((event, p), "") for p in players))
        reached |= {(event, p): date for p in players}
        rows.append([
            int(m["match_id"]), season, date, m["starts_at"], m.get("earlier_start"), m["match_date"], m["tournament"], event, m["round"], main, m["status"], m["outcome"],
            SURFACE.get(m["surface"], m["surface"]), tour == "atp" and main and m["tournament"] in SLAMS,
            *players, m["sets1"], m["sets2"], m["games1"], m["games2"], None if m["winner_id"] is None else str(m["winner_id"]),
        ])
    table = pd.DataFrame(rows, columns=COLUMNS)
    table["five"] = table["five"].astype(bool)
    return table


def load(tour, seasons):
    """Completed matches in date order, with what the ratings learn from. Retirements, walkovers, and defaults are left out.

    `home_win` says whether player a won: it is the name that the shared scoring code uses. Nobody is at home.
    """
    table = pd.concat([part for season in seasons if len(part := read(tour, season))], ignore_index=True)
    table = table[(table["status"] == "final") & (table["outcome"] == "completed") & (table["a_games"] + table["b_games"] > 0)].copy()
    table["day"] = (pd.to_datetime(table["date"]) - pd.Timestamp("2000-01-01")).dt.days
    table["share"] = 100 * (table["a_games"] - table["b_games"]) / (table["a_games"] + table["b_games"])
    table["home_win"] = (table["a_sets"] > table["b_sets"]).astype(int)
    table["surface"] = table["surface"].where(table["surface"].notna(), None)
    return table.sort_values(["day", "id"], kind="stable").reset_index(drop=True)


def read_schedule(tour, season):
    """A season in the columns that the shared code for schedules and the live record expects (nocap/engine/schedule.py).

    Scores are sets. A match that was not completed, or that ended with no known start,
    counts as called off, so that it is never scored. One with no time yet is listed at
    the end of its day. The live record asks again for the real start once it is over.
    `startDate` is the earliest time at which play may have begun, so that a prediction
    saved after a suspension never counts. `listedStart` is the time listed now.
    """
    table, known = read(tour, season), names(tour)
    listed = table["starts_at"].fillna(table["listed"] + "T23:59:00.000Z")
    earlier = table["earlier_start"].where(table["earlier_start"].notna(), None)
    done = table["status"] == "final"
    counts = done & (table["outcome"] == "completed") & table["starts_at"].notna()
    return pd.DataFrame({
        "id": table["id"],
        "startDate": [min(start, first) if first else start for start, first in zip(listed, earlier)],
        "listedStart": listed,
        "startTimeTbd": table["starts_at"].isna(),
        "status": table["status"].mask(done & ~counts, "canceled"),
        "neutralSite": True,
        "homeTeam": table["a"].map(known), "homeTeamId": table["a"], "homePoints": table["a_sets"],
        "awayTeam": table["b"].map(known), "awayTeamId": table["b"], "awayPoints": table["b_sets"],
        **{column: table[column] for column in ("event", "round", "main", "surface", "five")},
    })


def old_inputs(tour):
    """The schedule and results, and when our copy was saved, if the source did not answer today."""
    path = RAW.parent / COPIES.format(tour)
    return {"schedule and results": json.loads(path.read_text())} if path.exists() else {}
