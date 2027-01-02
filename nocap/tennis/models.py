"""Our tennis models, one for each tour: their settings, and what their cards say."""

from types import SimpleNamespace

from nocap.tennis.ratings import Settings

TOURS = {"atp": "ATP", "wta": "WTA"}
SETTINGS = {  # chosen on 2011-2022: see experiments/tennis.md
    "atp": Settings(noise=1100, newcomer=90, start=-6, drift=0.25, surface=40, surface_drift=0.003, win=11, five=0.6),
    "wta": Settings(noise=900, newcomer=200, start=-15, drift=0.34, surface=20, surface_drift=0.1, win=10),
}
# Our real error about players over the one that the ratings claim, as variances, in 2011-2022. The women's real luck is
# larger than `noise` by about as much, so this changes the points we report, and cancels in the range (`chance` in predictor.py).
WIDER = {"atp": 1.0, "wta": 1.5}
VERSION = "0.1.0"
FIT_SEASONS = 5  # how far back the weights look
PRACTICE_SEASONS = range(2011, 2023)
TEST_SEASONS = range(2011, 2027)
UNSEEN_SEASONS = range(2023, 2027)  # never used to choose anything. See docs/evaluation.md.
ACTIVE = 730  # days without a match before a player leaves the published ratings
CREDIT = "Tennis data from AcesAPI."


def model(tour):
    return f"{tour}-player-ratings"


def about(tour):
    """What the scripts that every league shares need to know about one tour."""
    return SimpleNamespace(
        NAME=f"{TOURS[tour]} tennis", SETTINGS={model(tour): SETTINGS[tour]}, BASELINE=f"{tour}-coin-flip", CREDIT=CREDIT, OFF_SEASON=set(),
    )


# ---------- what the cards say ----------

SUMMARIES = {
    "player-ratings": "Rates every {} singles player from who won and by how many games, overall and on each surface. Updated daily.",
    "coin-flip": "Gives both {} players 50%. The baseline to beat.",
}
WEAKNESSES = {
    "player-ratings": [
        "Gives each player's chance if the match is completed. It leaves out retirements and walkovers, about 4% of matches.",
        "Does not know about injuries, illness, tiredness, or the weather.",
        "Knows only tour matches: main draws since 2007, and qualifying since 2022. It has not seen Challenger or ITF results, so it knows little about players who come from there.",
        "Starts someone it has never seen below the tour average, with a wide range.",
        "Slow to notice a player who comes back changed from a long break. Its range is too narrow then.",
        "Its 80% ranges are approximate, and leave out doubt about injuries or a surface you did not name. See docs/tennis-ranges.md.",
    ],
    "coin-flip": ["Ignores who is playing. Use it only as a comparison."],
}
DATA_SOURCES = [{
    "name": "AcesAPI match results",
    "license": "Allows published models and predictions, but not passing on the data. See docs/data-sources.md.",
    "url": "https://acesapi.com/",
}]


def match_card(tour):
    return {
        "sport": "tennis",
        "league": TOURS[tour],
        "question_types": ["winner"],
        "inputs": [
            {"name": "player_a", "description": "One player's name", "required": True},
            {"name": "player_b", "description": "The other player's name", "required": True},
            {"name": "surface", "description": "hard, clay, or grass. Taken from the schedule if the match is listed", "required": False},
            {"name": "best_of", "description": "3 or 5 sets. Taken from the schedule if the match is listed", "required": False},
        ],
    }
