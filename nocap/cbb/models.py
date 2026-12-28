"""Our college basketball models: their settings, and what their cards say."""

from nocap.engine.ratings import Settings

SETTINGS = {
    "cbb-roster-ratings": Settings(),
    # The first model: it knows how many players came back, and nothing about the ones who arrived.
    "cbb-team-ratings": Settings(turnover=0, arrived=0, origin=0, skill_back=0, skill_new=0, home_games=float("inf")),
}
NAME = "Men's college basketball"
BASELINE = "cbb-home-rate"
VERSION = "0.1.0"
FIT_SEASONS = 10  # how far back the weights and the baseline look
PRACTICE_SEASONS = range(2010, 2024)
TEST_SEASONS = range(2016, 2027)
UNSEEN_SEASONS = range(2024, 2027)  # never used to choose anything. See docs/evaluation.md.
OFF_SEASON = {7, 8, 9}  # months with no games
CREDIT = "Data provided by CollegeBasketballData.com."

# ---------- what the cards say ----------

SUMMARIES = {
    "cbb-roster-ratings": "Rates every Division I team in points from scores, updated daily. Starts each season from who came back, who arrived, and how good they were.",
    "cbb-team-ratings": "Our first ratings model. Knows how much of each roster came back, but nothing about new players.",
    BASELINE: "Gives every home team the recent home win rate, and 50% at neutral sites. The baseline to beat.",
}
LIMITS = [
    "Does not know about injuries, suspensions, lineups, travel, or rest.",
    "Rosters are as the source lists them today, which may include players who joined or left during a season.",
    "Covers games between two Division I teams only.",
]
WEAKNESSES = {
    "cbb-roster-ratings": ["Does not rate players with no college minutes last season, such as freshmen.", *LIMITS],
    "cbb-team-ratings": ["Counts every new player as unknown, including transfers.", "Gives every home team the same home advantage.", *LIMITS],
    BASELINE: ["Ignores which teams are playing. Use it only as a comparison."],
}
GAME_CARD = {
    "sport": "basketball",
    "league": "NCAA Division I men",
    "question_types": ["winner"],
    "inputs": [
        {"name": "home", "description": "Home team name, or either team at a neutral site", "required": True},
        {"name": "away", "description": "Away team name", "required": True},
        {"name": "neutral_site", "description": "True if neither team is at home", "required": False},
    ],
}
DATA_SOURCES = [{
    "name": "CollegeBasketballData.com game results, rosters, and player minutes",
    "license": "Allows published models and predictions, but not republishing the data. See docs/data-sources.md.",
    "url": "https://collegebasketballdata.com/",
}]
