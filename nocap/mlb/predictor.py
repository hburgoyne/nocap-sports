"""Predict one MLB game from today's published ratings, or from the files in this repo before a season starts."""

from datetime import datetime, timezone

from nocap.catalog import MODELS_DIR, NotCovered, find, get_card, list_models, load, primary, slug, winner_prediction
from nocap.engine.predictor import PLACES, League, freshness, locate
from nocap.mlb import models
from nocap.mlb.ratings import Ratings
from nocap.mlb.uncertainty import is_late
from nocap.stats import range80

RATINGS = MODELS_DIR / "mlb-ratings.json"
RESULTS = MODELS_DIR / "mlb-results.json"
DEFAULT = primary("mlb")
LEAGUE = League("mlb", {}, "team", "Use the full team name.")  # only to download the published ratings

TEAMS = {
    "ANA": "Los Angeles Angels", "ARI": "Arizona Diamondbacks", "ATH": "Athletics",
    "ATL": "Atlanta Braves", "BAL": "Baltimore Orioles", "BOS": "Boston Red Sox",
    "CHA": "Chicago White Sox", "CHN": "Chicago Cubs", "CIN": "Cincinnati Reds",
    "CLE": "Cleveland Guardians", "COL": "Colorado Rockies", "DET": "Detroit Tigers",
    "HOU": "Houston Astros", "KCA": "Kansas City Royals", "LAN": "Los Angeles Dodgers",
    "MIA": "Miami Marlins", "MIL": "Milwaukee Brewers", "MIN": "Minnesota Twins",
    "NYA": "New York Yankees", "NYN": "New York Mets", "PHI": "Philadelphia Phillies",
    "PIT": "Pittsburgh Pirates", "SDN": "San Diego Padres", "SEA": "Seattle Mariners",
    "SFN": "San Francisco Giants", "SLN": "St. Louis Cardinals", "TBA": "Tampa Bay Rays",
    "TEX": "Texas Rangers", "TOR": "Toronto Blue Jays", "WAS": "Washington Nationals",
}
# Common abbreviations that differ from Retrosheet's ids.
ABBREVIATIONS = {
    "LAA": "ANA", "AZ": "ARI", "OAK": "ATH", "CWS": "CHA", "CHW": "CHA", "CHC": "CHN",
    "KC": "KCA", "KCR": "KCA", "LAD": "LAN", "NYY": "NYA", "NYM": "NYN", "SD": "SDN",
    "SDP": "SDN", "SF": "SFN", "SFG": "SFN", "STL": "SLN", "TB": "TBA", "TBR": "TBA",
    "WSH": "WAS", "WSN": "WAS",
}
NICKNAMES = {"as": "athletics", "d": "", "backs": "diamondbacks", "dbacks": "diamondbacks"}  # the A's and the D-backs


def _find_team(query):
    code = query.strip().upper()
    code = ABBREVIATIONS.get(code, code)
    if code in TEAMS:
        return code
    words = {**PLACES, **NICKNAMES}
    spelled = " ".join(words.get(word, word) for word in slug(query).split("-")).replace("-", " ")
    return find(spelled, TEAMS, "team", "Use the full team name.")


def _probability(model, features):
    if model == models.ENSEMBLE:
        return models.combine([_probability(m, features) for m in models.ENSEMBLE_OF])
    weights = load(MODELS_DIR / model / "weights.json")
    columns = models.MODELS[model]
    coefficients = [weights["intercept"], *(weights["coefficients"][c] for c in columns)]
    return models.predict(coefficients, [features[c] for c in columns])


def current_ratings():
    """Today's ratings, or the ones in this repo, whichever count later games."""
    saved = load(RATINGS)
    try:
        live = LEAGUE.current_ratings()
    except ValueError:  # none are published before the season's first schedule
        return saved
    return live if live["results_through"] >= saved["results_through"] else saved


def _chance(card, home, away, month, ratings, starters):
    """The home team's chance of winning, and its 80% range."""
    p = float(_probability(card["id"], ratings.features(home, away, starters.get("home"), starters.get("away"))))
    spread = card["uncertainty"]
    variance = 2 * spread["team_from_august" if is_late(month) else "team_through_july"] + sum(
        spread["starter"] if side in starters else spread.get("starter_unnamed", spread["starter"])
        for side in ("home", "away")
    )
    return p, range80(p, variance)


def estimate(home, away, day, neutral_site, saved):
    """The default model's probability and range, for the live record. Team names, and no pitchers."""
    return _chance(get_card(DEFAULT), _find_team(home), _find_team(away), day.month, Ratings.from_dict(saved), {})


def predict_game(
    home, away, starts_at=None, home_starter=None, away_starter=None, model=DEFAULT, now=None, ratings=None
):
    """Return a prediction in the shared format (public/schema/prediction.schema.json).

    Teams and pitchers can be names or ids. With no `starts_at`, it predicts the
    teams' next scheduled game. `ratings` replaces the published ratings.
    """
    choices = [known["id"] for known in list_models() if known["id"].startswith("mlb-")]
    if model not in choices:
        raise ValueError(f"{model!r} is not a baseball model. Choose from: {', '.join(choices)}")
    card = get_card(model)
    home, away = _find_team(home), _find_team(away)
    if home == away:
        raise ValueError("Home and away must be different teams.")

    now, saved, asked = now or datetime.now(timezone.utc), ratings or current_ratings(), home
    home, away, start, game, notes = locate(home, away, starts_at, now, saved, TEAMS)
    if home != asked:  # the schedule has them the other way round, so the pitchers swap too
        home_starter, away_starter = away_starter, home_starter
    ratings, names = Ratings.from_dict(saved), saved["starter_names"]
    if not ratings.season <= start.year <= ratings.season + 1:
        raise NotCovered(
            f"Ratings end on {saved['results_through']}, too far from a {start.year} game."
        )
    ratings.start_season(start.year)

    given = {"home": home_starter, "away": away_starter}
    hint = "If he has no major league starts before this season, leave him out."
    starters = {
        side: find(name, names, "starting pitcher", hint) for side, name in given.items() if name
    }
    if len(starters) == 2 and starters["home"] == starters["away"]:
        raise ValueError("The same pitcher cannot start for both teams.")

    updated, warnings = freshness(saved, now)
    warnings += notes
    missing = ["injuries", "lineups"] + ([] if "updated_at" in saved else [f"game results after {saved['results_through']}"])
    if any(i["name"] == "home_starter" for i in card["inputs"]):
        missing += [f"{side} starting pitcher" for side in given if side not in starters]
    elif starters:
        warnings.append(f"{model} does not use starting pitchers, so they were ignored.")
        starters = {}
    if card["status"]["status"] == "deprecated":
        warnings.append(f"{model} is deprecated. {DEFAULT} is the primary model.")
    if game and game["home"] != home:
        warnings.append(f"The schedule lists this game at {TEAMS[game['home']]}'s home. Check which team is at home.")
    if not game and not 4 <= start.month <= 9:
        warnings.append("Tested on regular-season games only, not spring training or the postseason.")

    return winner_prediction(
        card, "mlb", start, now, (home, TEAMS[home]), (away, TEAMS[away]),
        *_chance(card, home, away, start.month, ratings, starters),
        {"on_schedule": game is not None, "ratings": updated,
         **{f"{side}_starter": names[key] for side, key in starters.items()}}, missing, warnings,
    )
