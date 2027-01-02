"""Our tennis models: their settings, and what their cards say."""

from nocap.tennis.ratings import Settings

SETTINGS = {  # chosen on 2011-2022: see experiments/tennis.md
    "atp": Settings(noise=1100, newcomer=90, start=-6, drift=0.25, surface=40, surface_drift=0.003, win=11, five=0.6),
    "wta": Settings(noise=900, newcomer=200, start=-15, drift=0.34, surface=20, surface_drift=0.1, win=10),
}
FIT_SEASONS = 5  # how far back the weights look
PRACTICE_SEASONS = range(2011, 2023)
TEST_SEASONS = range(2011, 2027)
UNSEEN_SEASONS = range(2023, 2027)  # never used to choose anything. See docs/evaluation.md.
