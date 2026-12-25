"""Predict one game from the published model files. Needs no downloads."""

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from nocap.mlb import models
from nocap.mlb.ratings import Ratings
from nocap.mlb.uncertainty import is_late, range80

MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
RATINGS = MODELS_DIR / "mlb-ratings.json"
RESULTS = MODELS_DIR / "mlb-results.json"
DEFAULT = "mlb-runs-starters"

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


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _words(name):
    """Lowercase words without accents or punctuation. "J. P." becomes "jp"."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    plain = " ".join(re.sub(r"[^a-z0-9]+", " ", plain.replace("'", "")).split())
    return set(re.sub(r"\b(\w) (?=\w\b)", r"\1", plain).split())


def _find(query, names, kind, hint):
    """The id that `query` refers to. Accepts an id, or a name that fits only one entry."""
    if query in names:
        return query
    words = _words(query)
    found = {
        key: name for key, name in names.items()
        if words and (words <= _words(name) or _words(name) <= words)
    }
    if len(found) == 1:
        return next(iter(found))
    if found:
        options = ", ".join(f"{name} ({key})" for key, name in found.items())
        raise ValueError(f"{query!r} fits more than one {kind}. Use an id: {options}")
    raise ValueError(f"No {kind} found for {query!r}. {hint}")


def _find_team(query):
    code = query.strip().upper()
    code = ABBREVIATIONS.get(code, code)
    return code if code in TEAMS else _find(query, TEAMS, "team", "Use the full team name.")


def list_models():
    return [_load(path) for path in sorted(MODELS_DIR.glob("*/card.json"))]


def get_card(model):
    cards = {card["id"]: card for card in list_models()}
    if model not in cards:
        raise ValueError(f"Unknown model {model!r}. Choose from: {', '.join(cards)}")
    return cards[model]


def get_results(model):
    get_card(model)
    return _load(RESULTS)["models"][model]


def _probability(model, features):
    if model == models.ENSEMBLE:
        return models.combine([_probability(m, features) for m in models.ENSEMBLE_OF])
    weights = _load(MODELS_DIR / model / "weights.json")
    columns = models.MODELS[model]
    coefficients = [weights["intercept"], *(weights["coefficients"][c] for c in columns)]
    return models.predict(coefficients, [features[c] for c in columns])


def predict_game(
    home, away, starts_at, home_starter=None, away_starter=None, model=DEFAULT, now=None
):
    """Return a prediction in the shared format (public/schema/prediction.schema.json).

    Teams and pitchers can be names or ids.
    """
    card = get_card(model)
    home, away = _find_team(home), _find_team(away)
    if home == away:
        raise ValueError("Home and away must be different teams.")

    start = datetime.fromisoformat(starts_at)
    if start.tzinfo is None:
        raise ValueError("starts_at needs a time zone, such as 2027-04-01T19:10:00-07:00.")
    now = now or datetime.now(timezone.utc)
    if start <= now:
        raise ValueError("This model predicts games that have not started.")

    saved = _load(RATINGS)
    ratings, names = Ratings.from_dict(saved), saved["starter_names"]
    if not ratings.season <= start.year <= ratings.season + 1:
        raise ValueError(
            f"Ratings end on {saved['results_through']}, too far from a {start.year} game."
        )
    ratings.start_season(start.year)

    given = {"home": home_starter, "away": away_starter}
    hint = "If he has no recent major league starts, leave him out."
    starters = {
        side: _find(name, names, "starting pitcher", hint) for side, name in given.items() if name
    }
    if len(starters) == 2 and starters["home"] == starters["away"]:
        raise ValueError("The same pitcher cannot start for both teams.")

    missing, warnings = [f"game results after {saved['results_through']}"], []
    if any(i["name"] == "home_starter" for i in card["inputs"]):
        missing += [f"{side} starting pitcher" for side in given if side not in starters]
    elif starters:
        warnings.append(f"{model} does not use starting pitchers, so they were ignored.")
        starters = {}
    if not 4 <= start.month <= 9:
        warnings.append("Tested on regular-season games only, not spring training or the postseason.")

    features = ratings.features(home, away, starters.get("home"), starters.get("away"))
    p = float(_probability(model, features))
    spread = card["uncertainty"]
    team = spread["team_from_august" if is_late(start.month) else "team_through_july"]
    variance = 2 * team + sum(
        spread["starter"] if side in starters else spread.get("starter_unnamed", spread["starter"])
        for side in given
    )
    low, high = (float(x) for x in range80(p, variance))
    return {
        "schema_version": "0.1",
        "event": {
            "sport": "baseball",
            "league": "MLB",
            "event_id": f"mlb-{start:%Y-%m-%dT%H%M}-{away}-{home}".lower(),
            "starts_at": start.isoformat(),
            "participants": [
                {"id": home, "name": TEAMS[home], "role": "home"},
                {"id": away, "name": TEAMS[away], "role": "away"},
            ],
        },
        "question": {"type": "winner", "text": "Who wins the game?"},
        "outcomes": [
            {"outcome": home, "probability": round(p, 3), "range_80": [round(low, 3), round(high, 3)]},
            {
                "outcome": away,
                "probability": round(1 - p, 3),
                "range_80": [round(1 - high, 3), round(1 - low, 3)],
            },
        ],
        "as_of": now.isoformat(timespec="seconds"),
        "model": {"id": model, "version": card["version"]},
        "inputs": {f"{side}_starter": names[key] for side, key in starters.items()},
        "missing_inputs": missing,
        "warnings": warnings,
    }
