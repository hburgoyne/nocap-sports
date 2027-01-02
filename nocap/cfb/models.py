"""Our college football model: its settings, and what its card says."""

from nocap.engine.ratings import Settings

NAME = "College football"
SETTINGS = {
    "cfb-team-ratings": Settings(  # noise, drift, summer, and newcomer set how wide the ranges are: see experiments/cfb.md
        noise=218.0, home=2.5, drift=0.1, keep=0.7, summer=40.0, turnover=0, newcomer=149.0, home_games=float("inf"),
    ),
}
BASELINE = "cfb-home-rate"
VERSION = "0.1.0"
BOWL_DOUBT = 45.0  # extra variance, in points squared, in the range of a bowl or playoff game. It changes no probability
FIT_SEASONS = 10  # how far back the weights and the baseline look
PRACTICE_SEASONS = range(2010, 2023)
TEST_SEASONS = range(2010, 2026)
UNSEEN_SEASONS = range(2023, 2026)  # never used to choose anything. See docs/evaluation.md.
OFF_SEASON = {2, 3, 4, 5, 6, 7}  # months with no games
CREDIT = "Data provided by CollegeFootballData.com."

# ---------- what the cards say ----------

SUMMARIES = {
    "cfb-team-ratings": "Rates every team in the top division (FBS) in points from scores, updated daily. Knows who each team played and where.",
    BASELINE: "Gives every home team the recent home win rate, and 50% at neutral sites. The baseline to beat.",
}
WEAKNESSES = {
    "cfb-team-ratings": [
        "Does not know about players: injuries, transfers, recruits, or a new quarterback.",
        "Bowls and playoffs can surprise it, so their ranges are wider. Players sit out or transfer, and coaches leave, after the regular season.",
        "Starts each season from last season's ratings, so it is least sure in September.",
        "Does not know about weather, travel, or rest.",
        "Covers games between two FBS teams only, and ignores their games against smaller divisions.",
    ],
    BASELINE: ["Ignores which teams are playing. Use it only as a comparison."],
}
GAME_CARD = {
    "sport": "football",
    "league": "NCAA Division I FBS",
    "question_types": ["winner"],
    "inputs": [
        {"name": "home", "description": "Home team name, or either team at a neutral site", "required": True},
        {"name": "away", "description": "Away team name", "required": True},
        {"name": "neutral_site", "description": "True if neither team is at home", "required": False},
    ],
}
DATA_SOURCES = [{
    "name": "CollegeFootballData.com game results",
    "license": "Allows published models and predictions, but not republishing the data. See docs/data-sources.md.",
    "url": "https://collegefootballdata.com/",
}]
