"""Our NBA model: its settings, and what its card says."""

from nocap.engine.ratings import Settings

NAME = "NBA"
SETTINGS = {
    "nba-team-ratings": Settings(
        noise=148.0, home=2.3, drift=0.04, keep=0.65, summer=6.0, newcomer=30.0,
        home_games=40.0, home_memory=0.4, tired=1.8,
    ),
}
BASELINE = "nba-home-rate"
VERSION = "0.2.0"
PLAIN_VERSION = "0.1.0"  # the same model without our injury list, which stays in the live record for comparison
FIT_SEASONS = 5  # how far back the weights and the baseline look. Home advantage is shrinking
PRACTICE_SEASONS = range(2008, 2023)
TEST_SEASONS = range(2016, 2027)
UNSEEN_SEASONS = range(2023, 2027)  # never used to choose anything. See docs/evaluation.md.
OFF_SEASON = {7, 8, 9}  # months with no games
CREDIT = "NBA results from BALLDONTLIE."

# ---------- what the cards say ----------

SUMMARIES = {
    "nba-team-ratings": "Rates every NBA team in points from scores, updated daily. Knows each team's home edge, who played the night before, and which regulars are out.",
    BASELINE: "Gives every home team the recent home win rate, and 50% at neutral sites. The baseline to beat.",
}
WEAKNESSES = {
    "nba-team-ratings": [
        "Checks the injury list once a day, so it misses later news. Pass home_out and away_out if you know more.",
        "The test scores here are without injuries, because we have no record of what was known before past games.",
        "What a player is worth comes from box scores, which miss much of defense, and is refreshed about once a month at best. New players count for nothing until then.",
        "Does not know about trades, returning players, or who else is in the lineup.",
        "Starts each season from last season's ratings, so summer signings and the draft are missed until games are played.",
        "The data does not mark neutral sites. Regular-season games abroad count as home games unless you say otherwise.",
    ],
    BASELINE: ["Ignores which teams are playing. Use it only as a comparison."],
}
GAME_CARD = {
    "sport": "basketball",
    "league": "NBA",
    "question_types": ["winner"],
    "inputs": [
        {"name": "home", "description": "Home team name, or either team at a neutral site", "required": True},
        {"name": "away", "description": "Away team name", "required": True},
        {"name": "neutral_site", "description": "True if neither team is at home", "required": False},
        {"name": "home_out", "description": "Names of home players who are out and have played in the last 10 games. Replaces our own list. Not used by the baseline", "required": False},
        {"name": "away_out", "description": "The same for the away team", "required": False},
    ],
}
DATA_SOURCES = [{
    "name": "BALLDONTLIE game results, player box scores, and injuries",
    "license": "Allows commercial use and models. It does not speak for the NBA. See docs/data-sources.md.",
    "url": "https://www.balldontlie.io/",
}]
