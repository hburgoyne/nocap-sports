"""Predict one game from the published model files. Needs no downloads."""

import json
from datetime import datetime, timezone
from pathlib import Path

from nocap.mlb import models
from nocap.mlb.ratings import Ratings

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"
DEFAULT = "mlb-runs-starters"

TEAM_NAMES = {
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


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def list_models():
    return [_load(path) for path in sorted(MODELS_DIR.glob("*/card.json"))]


def get_card(model):
    cards = {card["id"]: card for card in list_models()}
    if model not in cards:
        raise ValueError(f"Unknown model {model!r}. Choose from: {', '.join(cards)}")
    return cards[model]


def find_starters(name):
    """Look up starting pitcher ids by name."""
    names = _load(MODELS_DIR / "mlb-ratings.json")["starter_names"]
    words = name.lower().split()
    return [
        {"id": pitcher, "name": full} for pitcher, full in names.items()
        if all(word in full.lower() for word in words)
    ]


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
    """Return a prediction in the shared format (public/schema/prediction.schema.json)."""
    card = get_card(model)
    for team in (home, away):
        if team not in TEAM_NAMES:
            raise ValueError(f"Unknown team {team!r}. Choose from: {', '.join(TEAM_NAMES)}")
    if home == away:
        raise ValueError("Home and away must be different teams.")
    start = datetime.fromisoformat(starts_at)
    if start.tzinfo is None:
        raise ValueError("starts_at needs a time zone, such as 2027-04-01T19:10:00-07:00.")
    now = now or datetime.now(timezone.utc)
    if start <= now:
        raise ValueError("This model predicts games that have not started.")

    saved = _load(MODELS_DIR / "mlb-ratings.json")
    ratings = Ratings.from_dict(saved)
    for pitcher in (home_starter, away_starter):
        if pitcher is not None and pitcher not in saved["starter_names"]:
            raise ValueError(
                f"Unknown pitcher id {pitcher!r}. Look it up with find_starters, "
                "or leave it out if he has no major league starts."
            )
    if start.year < ratings.season:
        raise ValueError(f"Ratings already include {ratings.season}.")
    ratings.start_season(start.year)
    p = float(_probability(model, ratings.features(home, away, home_starter, away_starter)))

    missing = [f"game results after {saved['results_through']}"]
    if model in (models.ENSEMBLE, "mlb-runs-starters"):
        missing += [
            f"{side} starting pitcher"
            for side, pitcher in (("home", home_starter), ("away", away_starter))
            if pitcher is None
        ]
    p = round(p, 4)
    return {
        "schema_version": "0.1",
        "event": {
            "sport": "baseball",
            "league": "MLB",
            "event_id": f"mlb-{start:%Y-%m-%dT%H%M}-{away}-{home}".lower(),
            "starts_at": start.isoformat(),
            "participants": [
                {"id": home, "name": TEAM_NAMES[home], "role": "home"},
                {"id": away, "name": TEAM_NAMES[away], "role": "away"},
            ],
        },
        "question": {"type": "winner", "text": "Who wins the game?"},
        "outcomes": [
            {"outcome": home, "probability": p},
            {"outcome": away, "probability": round(1 - p, 4)},
        ],
        "as_of": now.isoformat(timespec="seconds"),
        "model": {"id": model, "version": card["version"]},
        "missing_inputs": missing,
    }
