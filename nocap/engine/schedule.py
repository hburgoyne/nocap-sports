"""Read a season's games. Every league's data.py returns them with the same columns:

id, startDate, startTimeTbd, status ("scheduled", "final", or anything else),
seasonType, neutralSite, and for each side homeTeam, homeTeamId, homeConference,
homePoints.
"""

from pathlib import Path

import pandas as pd

from nocap.catalog import slug

PROBLEMS = Path("problems.txt")
CALLED_OFF = ["postponed", "canceled", "cancelled"]


def upcoming(games, now, days=7):
    """The next week's games in Eastern time, so that a prediction needs only two team names."""
    starts = pd.to_datetime(games["startDate"], utc=True)
    games = games.assign(starts=starts.dt.tz_convert("America/New_York"))
    today = pd.Timestamp(now).tz_convert("America/New_York").normalize()
    opens = pd.Series(pd.Timestamp(now), games.index).mask(games["startTimeTbd"].astype(bool), today)  # no time yet, so any time today
    soon = games[(games["status"] == "scheduled") & (starts >= opens) & (starts <= now + pd.Timedelta(days=days))]
    return [
        {"home": slug(g["homeTeam"]), "away": slug(g["awayTeam"]), "starts_at": g["starts"].isoformat(),
         "neutral_site": bool(g["neutralSite"]), "time_set": not g["startTimeTbd"]}
        for g in soon.sort_values(["starts", "id"]).to_dict("records")
    ]


def points(games):
    """Both teams' scores as numbers, whatever the source sent. Anything that cannot be a score is missing."""
    found = games[["homePoints", "awayPoints"]].apply(pd.to_numeric, errors="coerce").astype(float)
    return found.where((found >= 0) & (found % 1 == 0))


def scored(games):
    """Which games have a real score for both teams. A source can call a game final before it has one."""
    return points(games).notna().all(axis=1)


def decided(games):
    """The games that are over and have a winner, with their scores as whole numbers."""
    found = points(games)
    # A tie is an error in basketball data, and too rare in the NFL to be worth handling.
    won = (games["status"] == "final") & found.notna().all(axis=1) & (found["homePoints"] != found["awayPoints"])
    return games[won].assign(**found[won].astype(int))


def missing_results(games, now):
    """How many games should be over but have no result, counting from the last result the source gave.

    A source can keep answering and stop adding results, and then its file looks
    healthy. One old game that never got a score does not count, because later
    results show that the source is still working.
    """
    starts = pd.to_datetime(games["startDate"], utc=True)
    called_off = games["status"].isin(CALLED_OFF)
    over = (games["status"] == "final") & scored(games)
    if unscored := ((games["status"] == "final") & ~over).sum():
        print(f"::warning::{unscored} finished games have no usable score, so they are left out until they do.")
    last = starts[over & (starts <= now)].max()
    due = starts.between(now - pd.Timedelta(days=7), now - pd.Timedelta(hours=12))
    return int((due & ~over & ~called_off & ~(starts <= last)).sum())


def report(ratings):
    """Tell us what a prediction will warn about. The daily job fails at its end if this file exists."""
    found = []
    if ratings["missing_results"]:
        found.append(f"{ratings['missing_results']} games should be over but have no result. The source may have stopped updating.")
    found += [f"Out of date: {name}, last updated {when}." for name, when in ratings.get("old_inputs", {}).items()]
    if found:
        PROBLEMS.write_text("\n".join(found) + "\n")


def teams(games):
    """Each team's name and conference, by the source's id."""
    found = {}
    for side in ("away", "home"):
        for team, name, conference in zip(
            games[f"{side}TeamId"], games[f"{side}Team"], games[f"{side}Conference"]
        ):
            found[team] = {"name": name, "conference": conference}
    return found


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


def finished(games, season):
    """One row per finished game, in date order."""
    games = decided(games)
    table = describe(games, season)
    table["home_points"] = games["homePoints"]
    table["away_points"] = games["awayPoints"]
    table["margin"] = table["home_points"] - table["away_points"]
    table["home_win"] = (table["margin"] > 0).astype(int)
    table = table.drop_duplicates(["date", "home", "away"])
    return table.sort_values(["date", "home"], kind="stable")
