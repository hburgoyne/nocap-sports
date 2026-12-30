"""Predict one NFL game from today's published ratings and news about players."""

from datetime import date

from nocap.catalog import find, slug
from nocap.engine.predictor import PLACES, League
from nocap.nfl.teams import TEAMS

# Other names for a team, as ids. Any word that fits one team, such as "Chiefs", also works.
NICKNAMES = {short.lower(): slug(name) for short, name in TEAMS.items()} | {
    "la": ("los-angeles-rams", "los-angeles-chargers"), "lar": "los-angeles-rams", "niners": "san-francisco-49ers",
    "bucs": "tampa-bay-buccaneers", "pats": "new-england-patriots", "jags": "jacksonville-jaguars",
    "was": "washington-commanders", "wsh": "washington-commanders", "gnb": "green-bay-packers",
    "kan": "kansas-city-chiefs", "nwe": "new-england-patriots", "nor": "new-orleans-saints",
    "sfo": "san-francisco-49ers", "tam": "tampa-bay-buccaneers", "jac": "jacksonville-jaguars",
}
LEAGUE = League("nfl", NICKNAMES, "NFL team", "Use the team's full name.", PLACES)


def predict_game(home, away, starts_at=None, neutral_site=None, home_quarterback=None, away_quarterback=None,
                 now=None, ratings=None):
    """League.predict_game, with a choice of quarterback for either team, and the players behind the number."""
    ratings = ratings or LEAGUE.current_ratings()
    names = {team["id"]: team["name"] for team in ratings["teams"]}
    chosen = {LEAGUE.find_team(team, names): quarterback
              for team, quarterback in ((home, home_quarterback), (away, away_quarterback)) if quarterback}
    teams = {}

    def with_news(ratings, start):
        """The players each team should have for this game."""
        teams.update({team["id"]: _start(_news_for(team, start.date()), chosen.get(team["id"])) for team in ratings["teams"]})
        return {**ratings, "teams": list(teams.values())}

    prediction = LEAGUE.predict_game(home, away, starts_at, neutral_site, now, ratings, with_news)
    later = False
    for side in prediction["event"]["participants"]:
        team, role = teams[side["id"]], side["role"]
        points, out = team["quarterbacks"], team.get("quarterbacks_out", [])
        better = [name for name in out if points[name] > points.get(team["quarterback"], -99)]
        prediction["inputs"][f"{role}_quarterback"] = team["quarterback"]
        prediction["inputs"][f"{role}_missing"] = better + team["missing"]
        if team["quarterback"] in out:
            prediction["warnings"].append(
                f"{team['quarterback']} was out or on reserve at the last update. Check that he will play."
            )
        if not team["injury_report"]:
            prediction["missing_inputs"].append(f"{role}_injury_report")
        later = later or team.get("later_game", False)
    if later:
        prediction["warnings"].append(
            "This is not the next game for both teams, so only players on reserve today count as missing. Some may be back by then."
        )
    elif prediction["missing_inputs"]:
        prediction["warnings"].append(
            "This week's final injury report was not out at the last update. Only players on reserve count as missing."
        )
    return prediction


def _news_for(team, day):
    """The team without this week's injury report, if the game is after its next one."""
    if not team.get("next_game") or day <= date.fromisoformat(team["next_game"]):
        return team
    return {**team, **team["later"], "injury_report": False, "later_game": True}


def _start(team, quarterback):
    """The team with another quarterback starting."""
    if not quarterback:
        return team
    points = team["quarterbacks"]
    name = find(quarterback, {name: name for name in points}, "quarterback", f"{team['name']} has: {', '.join(points)}.")
    return {**team, "quarterback": name, "news": points[name] + team["missing_points"]}
