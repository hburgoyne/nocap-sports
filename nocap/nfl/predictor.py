"""Predict one NFL game from today's published ratings and news about players."""

from nocap.catalog import find, slug
from nocap.engine.predictor import League
from nocap.nfl.teams import TEAMS

# Other names for a team, as ids. Any word that fits one team, such as "Chiefs", also works.
NICKNAMES = {short.lower(): slug(name) for short, name in TEAMS.items()} | {
    "lar": "los-angeles-rams", "la-rams": "los-angeles-rams", "la-chargers": "los-angeles-chargers",
    "ny-giants": "new-york-giants", "ny-jets": "new-york-jets", "niners": "san-francisco-49ers",
    "bucs": "tampa-bay-buccaneers", "pats": "new-england-patriots", "jags": "jacksonville-jaguars",
    "was": "washington-commanders", "wsh": "washington-commanders", "gnb": "green-bay-packers",
    "kan": "kansas-city-chiefs", "nwe": "new-england-patriots", "nor": "new-orleans-saints",
    "sfo": "san-francisco-49ers", "tam": "tampa-bay-buccaneers", "jac": "jacksonville-jaguars",
}
LEAGUE = League("nfl", NICKNAMES, "NFL team", "Use the team's full name.")


def predict_game(home, away, starts_at=None, neutral_site=None, home_quarterback=None, away_quarterback=None,
                 now=None, ratings=None):
    """League.predict_game, with a choice of quarterback for either team, and the players behind the number."""
    ratings = ratings or LEAGUE.current_ratings()
    names = {team["id"]: team["name"] for team in ratings["teams"]}
    chosen = {LEAGUE.find_team(team, names): quarterback
              for team, quarterback in ((home, home_quarterback), (away, away_quarterback)) if quarterback}
    ratings = {**ratings, "teams": [_start(team, chosen.get(team["id"])) for team in ratings["teams"]]}
    prediction = LEAGUE.predict_game(home, away, starts_at, neutral_site, now, ratings)

    teams = {team["id"]: team for team in ratings["teams"]}
    for side in prediction["event"]["participants"]:
        team = teams[side["id"]]
        prediction["inputs"][f"{side['role']}_quarterback"] = team["quarterback"]
        prediction["inputs"][f"{side['role']}_missing"] = team["missing"]
        if not team["injury_report"]:
            prediction["missing_inputs"].append(f"{side['role']}_injury_report")
    if prediction["missing_inputs"]:
        prediction["warnings"].append(
            "This week's final injury report was not out at the last update. Only players on reserve count as missing."
        )
    return prediction


def _start(team, quarterback):
    """The team with another quarterback starting."""
    if not quarterback:
        return team
    points = team["quarterbacks"]
    name = find(quarterback, {name: name for name in points}, "quarterback", f"{team['name']} has: {', '.join(points)}.")
    return {**team, "quarterback": name, "news": points[name] + team["missing_points"]}
