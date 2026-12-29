"""Our NFL models: their settings, and what their cards say."""

from nocap.engine.ratings import Settings

NAME = "NFL"
SHARED = {"noise": 157.0, "home": 1.9, "summer": 9.0, "home_games": float("inf")}
SETTINGS = {
    "nfl-injury-ratings": Settings(**SHARED, drift=0.05, keep=0.5, news=1.0),
    "nfl-team-ratings": Settings(**SHARED, drift=0.1, keep=0.6),
}
BASELINE = "nfl-home-rate"
VERSION = "0.1.0"
FIT_SEASONS = 10  # how far back the weights and the baseline look
PRACTICE_SEASONS = range(2010, 2022)
TEST_SEASONS = range(2010, 2027)
UNSEEN_SEASONS = range(2022, 2027)  # never used to choose anything. See docs/evaluation.md.
OFF_SEASON = {3, 4, 5, 6, 7, 8}  # months with no games
CREDIT = "NFL data from nflverse, CC BY 4.0."

# ---------- what the cards say ----------

SUMMARIES = {
    "nfl-injury-ratings": "Rates every NFL team in points from scores, then adds who is at quarterback and which regulars are out. Updated daily.",
    "nfl-team-ratings": "The same ratings from scores alone. It shows how much the news about players is worth.",
    BASELINE: "Gives every home team the recent home win rate, and 50% at neutral sites. The baseline to beat.",
}
WEAKNESSES = {
    "nfl-injury-ratings": [
        "Tested with the quarterback who really started, as if his name was always known before kickoff. The daily file takes the top healthy name on the depth chart, which was right about 96% of the time in 2025 and 2026.",
        "Counts every missing regular the same, whatever his position or talent. Only quarterbacks are judged by how well they play.",
        "Updated once a day, so it misses news from the hours before kickoff. Pass the quarterbacks by name if you know them.",
        "The range does not include doubt about how good a quarterback is, or about who will play.",
        "Does not know about weather, coaching changes, or teams resting players late in the season.",
    ],
    "nfl-team-ratings": ["Does not know about players: injuries, trades, or a new quarterback.", "Use it only as a comparison."],
    BASELINE: ["Ignores which teams are playing. Use it only as a comparison."],
}
GAME_CARD = {
    "sport": "football",
    "league": "NFL",
    "question_types": ["winner"],
    "inputs": [
        {"name": "home", "description": "Home team name, or either team at a neutral site", "required": True},
        {"name": "away", "description": "Away team name", "required": True},
        {"name": "home_quarterback", "description": "Starting quarterback, if not the one we expect", "required": False},
        {"name": "away_quarterback", "description": "Starting quarterback, if not the one we expect", "required": False},
        {"name": "neutral_site", "description": "True if neither team is at home", "required": False},
    ],
}
DATA_SOURCES = [{
    "name": "nflverse results, player stats, snap counts, rosters, and injury reports",
    "license": "CC BY 4.0. See docs/data-sources.md.",
    "url": "https://github.com/nflverse/nflverse-data",
}]
