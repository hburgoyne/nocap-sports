"""Our NHL model: its settings, and what its card says."""

from nocap.engine.ratings import Settings

NAME = "NHL"
SETTINGS = {
    "nhl-team-ratings": Settings(  # in goals. noise, drift, summer, and newcomer set how wide the ranges are: see experiments/nhl.md
        noise=3.0, home=0.15, drift=0.0003, keep=0.9, summer=0.015, newcomer=0.4,
        home_games=float("inf"), home_memory=0.5, tired=0.3,
    ),
}
BASELINE = "nhl-home-rate"
VERSION = "0.1.0"
FIT_SEASONS = 4  # how far back the weights and the baseline look
DIGITS = 4  # a goal is worth far more than a point, so ratings need finer rounding than in other sports
PRACTICE_SEASONS = range(2014, 2023)
TEST_SEASONS = range(2014, 2027)
UNSEEN_SEASONS = range(2023, 2027)  # never used to choose anything
ODDS_SEASONS = [2027]  # the only ones with closing odds that we may use
OFF_SEASON = {7, 8}  # months with no games. The season opens in late September
CREDIT = "NHL results from BALLDONTLIE and Puck API."

# ---------- what the cards say ----------

SUMMARIES = {
    "nhl-team-ratings": "Rates every NHL team in goals from scores and shots on goal, updated daily. Knows home ice and who played the night before.",
    BASELINE: "Gives every home team the recent home win rate, and 50% at neutral sites. The baseline to beat.",
}
WEAKNESSES = {
    "nhl-team-ratings": [
        "Does not know who is in goal. In our tests, naming both starters did not measurably help.",
        "Does not know about injuries, trades, or returning players.",
        "Hockey has more luck than most sports, so few games have a clear favorite.",
        "Starts each season from last season's ratings, so summer signings are missed until games are played.",
        "The data does not mark neutral sites. We guess them from arenas that host very few games.",
    ],
    BASELINE: ["Ignores which teams are playing. Use it only as a comparison."],
}
GAME_CARD = {
    "sport": "ice hockey",
    "league": "NHL",
    "question_types": ["winner"],
    "inputs": [
        {"name": "home", "description": "Home team name, or either team at a neutral site", "required": True},
        {"name": "away", "description": "Away team name", "required": True},
        {"name": "neutral_site", "description": "True if neither team is at home", "required": False},
    ],
}
DATA_SOURCES = [{
    "name": "BALLDONTLIE game results and shots on goal",
    "license": "Allows commercial use and models. It does not speak for the NHL. See docs/data-sources.md.",
    "url": "https://www.balldontlie.io/",
}]
