"""Predict one college football game from today's published ratings."""

from nocap.engine.predictor import League

# Other names for a school, as ids.
NICKNAMES = {
    "appalachian-state": "app-state", "brigham-young": "byu", "cal": "california", "central-florida": "ucf",
    "connecticut": "uconn", "fau": "florida-atlantic", "fiu": "florida-international", "louisiana-lafayette": "louisiana",
    "louisiana-monroe": "ul-monroe", "ulm": "ul-monroe", "louisiana-state": "lsu", "miami-fl": "miami", "miami-florida": "miami",
    "miami-ohio": "miami-oh", "middle-tennessee-state": "middle-tennessee", "miss-state": "mississippi-state",
    "mississippi": "ole-miss", "ndsu": "north-dakota-state", "niu": "northern-illinois", "north-carolina-state": "nc-state",
    "pitt": "pittsburgh", "sam-houston-state": "sam-houston", "usf": "south-florida",
    "southern-california": "usc", "southern-methodist": "smu", "southern-mississippi": "southern-miss",
    "texas-christian": "tcu", "texas-el-paso": "utep", "texas-san-antonio": "utsa",
    "alabama-birmingham": "uab", "nevada-las-vegas": "unlv", "umass": "massachusetts", "unc": "north-carolina", "wku": "western-kentucky",
}
LEAGUE = League("cfb", NICKNAMES, "FBS college football team", "Use the school's name without its nickname.",
                unknown=("injuries", "lineups"))
predict_game = LEAGUE.predict_game
