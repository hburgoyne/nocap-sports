"""Predict one NHL game from today's published ratings. Wins in overtime and shootouts count."""

from nocap.engine.predictor import PLACES, League

# Other names for a team, as ids. Any word that fits one team, such as "Bruins", also works.
NICKNAMES = {
    "ana": "anaheim-ducks", "bos": "boston-bruins", "buf": "buffalo-sabres", "car": "carolina-hurricanes",
    "canes": "carolina-hurricanes", "cbj": "columbus-blue-jackets", "jackets": "columbus-blue-jackets",
    "cgy": "calgary-flames", "chi": "chicago-blackhawks", "hawks": "chicago-blackhawks", "col": "colorado-avalanche",
    "avs": "colorado-avalanche", "dal": "dallas-stars", "det": "detroit-red-wings", "edm": "edmonton-oilers",
    "fla": "florida-panthers", "la": "los-angeles-kings", "lak": "los-angeles-kings", "min": "minnesota-wild",
    "mtl": "montreal-canadiens", "habs": "montreal-canadiens", "nj": "new-jersey-devils", "njd": "new-jersey-devils",
    "nsh": "nashville-predators", "preds": "nashville-predators",
    "new-york": ("new-york-rangers", "new-york-islanders"), "nyi": "new-york-islanders", "isles": "new-york-islanders",
    "nyr": "new-york-rangers", "ott": "ottawa-senators", "sens": "ottawa-senators", "phi": "philadelphia-flyers",
    "pit": "pittsburgh-penguins", "pens": "pittsburgh-penguins", "sea": "seattle-kraken", "sj": "san-jose-sharks",
    "sjs": "san-jose-sharks", "stl": "st-louis-blues", "tbl": "tampa-bay-lightning", "bolts": "tampa-bay-lightning",
    "tor": "toronto-maple-leafs", "leafs": "toronto-maple-leafs", "uta": "utah-mammoth", "utah-hockey-club": "utah-mammoth",
    "van": "vancouver-canucks", "nucks": "vancouver-canucks", "vgk": "vegas-golden-knights", "knights": "vegas-golden-knights",
    "las-vegas": "vegas-golden-knights", "wpg": "winnipeg-jets", "was": "washington-capitals", "wsh": "washington-capitals",
    "caps": "washington-capitals",
}


def league():
    """Made when first asked for, because it needs the model's published files."""
    return League("nhl", NICKNAMES, "NHL team", "Use the team's full name.", PLACES, unknown=("starting_goalies", "injuries"))
