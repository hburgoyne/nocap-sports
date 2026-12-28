"""Our NBA model: its settings, and what its card says."""

from nocap.basketball.ratings import Settings

NAME = "NBA"
SETTINGS = {
    "nba-team-ratings": Settings(
        noise=140.0, home=3.0, drift=0.05, keep=0.7, summer=8.0, newcomer=30.0,
        home_games=80.0, home_memory=0.8, tired=1.5,
    ),
}
BASELINE = "nba-home-rate"
VERSION = "0.1.0"
PRACTICE_SEASONS = range(2008, 2023)
TEST_SEASONS = range(2016, 2027)
UNSEEN_SEASONS = range(2023, 2027)  # never used to choose anything. See docs/evaluation.md.
CREDIT = "NBA results from BALLDONTLIE."
