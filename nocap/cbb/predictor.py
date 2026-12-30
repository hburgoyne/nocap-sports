"""Predict one college game from today's published ratings."""

from nocap.engine.predictor import League

# Other names for a school, as ids.
NICKNAMES = {
    "albany": "ualbany", "appalachian-state": "app-state", "california-state-long-beach": "long-beach-state",
    "central-florida": "ucf", "etsu": "east-tennessee-state",
    "fau": "florida-atlantic", "fiu": "florida-international", "liu": "long-island-university", "miss-state": "mississippi-state",
    "connecticut": "uconn", "louisiana-state": "lsu", "miami-fl": "miami",
    "miami-florida": "miami", "miami-ohio": "miami-oh", "mississippi": "ole-miss",
    "north-carolina-state": "nc-state", "penn": "pennsylvania", "pitt": "pittsburgh",
    "southern-california": "usc", "southern-methodist": "smu", "umass": "massachusetts",
    "unc": "north-carolina", "usc-upstate": "south-carolina-upstate",
}
LEAGUE = League("cbb", NICKNAMES, "Division I men's team", "Use the school's name without its nickname.",
                unknown=("injuries", "lineups"))
predict_game = LEAGUE.predict_game
