"""Read a season's games. Every league's data.py returns them with the same columns:

id, startDate, startTimeTbd, status ("scheduled", "final", or anything else),
seasonType, neutralSite, and for each side homeTeam, homeTeamId, homeConference,
homePoints.
"""

import pandas as pd

from nocap.catalog import slug


def current_season(today):
    """Seasons are named for the year they end."""
    return today.year + (today.month >= 7)


def upcoming(games, now, days=7):
    """The next week's games in Eastern time, so that a prediction needs only two team names."""
    starts = pd.to_datetime(games["startDate"], utc=True)
    games = games.assign(starts=starts.dt.tz_convert("America/New_York"))
    soon = games[(games["status"] == "scheduled") & starts.between(now, now + pd.Timedelta(days=days))]
    return [
        {"home": slug(g["homeTeam"]), "away": slug(g["awayTeam"]), "starts_at": g["starts"].isoformat(),
         "neutral_site": bool(g["neutralSite"]), "time_set": not g["startTimeTbd"]}
        for g in soon.sort_values(["starts", "id"]).to_dict("records")
    ]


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
    # A tied score is an error in the data.
    games = games[(games["status"] == "final") & (games["homePoints"] != games["awayPoints"])]
    table = describe(games, season)
    table["home_points"] = games["homePoints"].astype(int)
    table["away_points"] = games["awayPoints"].astype(int)
    table["margin"] = table["home_points"] - table["away_points"]
    table["home_win"] = (table["margin"] > 0).astype(int)
    table = table.drop_duplicates(["date", "home", "away"])
    return table.sort_values(["date", "home"], kind="stable")
