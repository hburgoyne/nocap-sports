"""Predict one NBA game from today's published ratings, and who is out."""

from datetime import date, timedelta

from nocap.catalog import MODELS_DIR, NotCovered, find, load, slug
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
LEAGUE = League("nba", NICKNAMES, "NBA team", "Use the team's full name.", PLACES)
ADJUSTED = 10  # games in a row. A team's rating already reflects a longer absence


def predict_game(home, away, starts_at=None, neutral_site=None, home_out=None, away_out=None,
                 now=None, ratings=None, players=None):
    """League.predict_game, less what each team loses without the players who are out.

    `home_out` and `away_out` are lists of names. An empty list means nobody is out,
    and None means you do not know. `players` replaces our file of what each is worth.
    """
    ratings = ratings or LEAGUE.current_ratings()
    players = players or load(MODELS_DIR / LEAGUE.model / "players.json")
    names = {team["id"]: team["name"] for team in ratings["teams"]}
    asked = {LEAGUE.find_team(team, names): out for team, out in ((home, home_out), (away, away_out))}
    found = {team: _players(out, team, names[team], players["players"]) for team, out in asked.items() if out is not None}
    if len({id(p) for out in found.values() for p in out}) < sum(map(len, found.values())):
        raise ValueError("The same player cannot be out for both teams.")
    lost, notes = {}, []

    def without(ratings, start):
        """The ratings, with each team's loss as news about its players."""
        recent = start.date() - date.fromisoformat(players["through"]) <= timedelta(days=30)
        for team, out in found.items():
            lost[team] = {}
            for p in out:
                long_gone = p["missed"] >= ADJUSTED
                lost[team][p["name"]] = 0.0 if long_gone and recent else -p["points"]
                if long_gone:
                    notes.append(
                        f"{p['name']} had missed {p['missed']} games in a row by {players['through']}. "
                        + ("We did not count him, because the ratings already reflect that." if recent else
                           "If he has not played since, leave him out of the list, because the ratings already reflect that."))
                if p["team"] != team:
                    notes.append(f"Our stats last saw {p['name']} with {names.get(p['team'], p['team'])}. Check that he is on this team.")
        return {**ratings, "teams": [
            {**team, "news": sum(lost[team["id"]].values())} if team["id"] in lost else team for team in ratings["teams"]
        ]} if found else ratings

    prediction = LEAGUE.predict_game(home, away, starts_at, neutral_site, now, ratings, without)
    sides = {side["role"]: side["id"] for side in prediction["event"]["participants"]}
    for role, team in sides.items():
        if team in lost:
            prediction["inputs"][f"{role}_out"] = list(lost[team])
        else:
            prediction["missing_inputs"].append(f"{role}_out")
    if lost:
        prediction["inputs"]["player_stats"] = f"Through {players['through']}"
        prediction["details"]["players_out_points"] = {name: round(p, 1) for out in lost.values() for name, p in out.items()}
    if prediction["missing_inputs"]:
        teams = " or ".join(names[sides[missing.removesuffix("_out")]] for missing in prediction["missing_inputs"])
        notes.append(f"This does not know who is out for {teams}. Look up the injury news, then ask again with "
                     f"{' and '.join(prediction['missing_inputs'])}.")
    prediction["warnings"] += notes
    return prediction


def _players(asked, team, name, players):
    """The players meant by these names, each once. Teammates are tried first."""
    found, ids = [], {}
    for p in players:  # two players can share a name
        ids[slug(p["name"]) if slug(p["name"]) not in ids else f"{slug(p['name'])}-{p['team']}"] = p
    everyone = {i: p["name"] for i, p in ids.items()}
    ours = {i: p["name"] for i, p in ids.items() if p["team"] == team}
    for query in asked:
        regulars = ", ".join(p["name"] for p in players if p["team"] == team and p["points"] > 0)
        hint = f"Check the spelling. If he is new to the league, leave him out: we have no stats for him. {name}'s regulars: {regulars}."
        try:
            i = find(query, ours, "player", hint)
        except NotCovered:
            i = find(query, everyone, "player", hint)
        if ids[i] not in found:
            found.append(ids[i])
    return found
