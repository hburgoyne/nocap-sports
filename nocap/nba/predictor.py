"""Predict one NBA game from today's published ratings."""

from nocap.engine.predictor import PLACES, League

# Other names for a team, as ids. Any word that fits one team, such as "Lakers", also works.
NICKNAMES = {
    "atl": "atlanta-hawks", "bkn": "brooklyn-nets", "bos": "boston-celtics", "cha": "charlotte-hornets",
    "chi": "chicago-bulls", "cle": "cleveland-cavaliers", "cavs": "cleveland-cavaliers",
    "dal": "dallas-mavericks", "mavs": "dallas-mavericks", "den": "denver-nuggets", "det": "detroit-pistons",
    "la": ("los-angeles-lakers", "la-clippers"), "los-angeles": ("los-angeles-lakers", "la-clippers"),
    "gsw": "golden-state-warriors", "hou": "houston-rockets", "ind": "indiana-pacers",
    "lac": "la-clippers", "los-angeles-clippers": "la-clippers", "lal": "los-angeles-lakers",
    "la-lakers": "los-angeles-lakers", "mem": "memphis-grizzlies", "mia": "miami-heat",
    "mil": "milwaukee-bucks", "min": "minnesota-timberwolves", "wolves": "minnesota-timberwolves",
    "nop": "new-orleans-pelicans", "nyk": "new-york-knicks", "okc": "oklahoma-city-thunder",
    "orl": "orlando-magic", "phi": "philadelphia-76ers", "sixers": "philadelphia-76ers",
    "philadelphia-sixers": "philadelphia-76ers", "phx": "phoenix-suns", "por": "portland-trail-blazers",
    "portland-blazers": "portland-trail-blazers", "sac": "sacramento-kings", "sas": "san-antonio-spurs",
    "tor": "toronto-raptors", "uta": "utah-jazz", "was": "washington-wizards",
}
LEAGUE = League("nba", NICKNAMES, "NBA team", "Use the team's full name.", PLACES, unknown=("injuries", "lineups"))
predict_game = LEAGUE.predict_game
