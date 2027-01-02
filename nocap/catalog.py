"""Published model files, name matching, and checks shared by every sport's predictor."""

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


class NotCovered(ValueError):
    """A sensible request that these models cannot answer."""


EASTERN = ZoneInfo("America/New_York")  # every league's schedule uses its dates
MODELS_DIR = Path(__file__).resolve().parent / "models"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def name_words(name):
    """Lowercase words without accents or punctuation. "J. P." becomes "jp"."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    plain = " ".join(re.sub(r"[^a-z0-9]+", " ", plain.replace("'", "")).split())
    return set(re.sub(r"\b(\w) (?=\w\b)", r"\1", plain).split())


def slug(name):
    """A readable id, such as "miami-oh" for "Miami (OH)"."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return "-".join(re.findall(r"[a-z0-9]+", re.sub(r"['.&]", "", plain)))


def find(query, names, kind, hint):
    """The id that `query` refers to. Accepts an id, or a name that fits only one entry."""
    if query in names:
        return query
    words = name_words(query)
    found = {
        key: name for key, name in names.items()
        if words and (words <= name_words(name) or name_words(name) <= words)
    }
    exact = [key for key, name in found.items() if name_words(name) == words]
    if len(found) == 1 or len(exact) == 1:
        return (exact or list(found))[0]
    if found:
        options = ", ".join(f"{name} ({key})" for key, name in found.items())
        raise ValueError(f"{query!r} fits more than one {kind}. Use an id: {options}")
    raise NotCovered(f"No {kind} found for {query!r}. {hint}")


def statuses():
    """Each model's place in the library. docs/model-status.md has the rules."""
    return load(MODELS_DIR / "status.json")


def primary(league):
    """The model our tools answer with, for a league such as "cbb"."""
    return next(m for m, about in statuses().items() if m.startswith(f"{league}-") and about["status"] == "primary")


def runs_on(model, day):
    """Whether the daily job still runs this model. A retired one stops after `runs_until`."""
    about = statuses()[model]
    return about["status"] != "deprecated" or day.isoformat() <= about.get("runs_until", "")


def list_models():
    known = statuses()
    cards = [load(path) for path in sorted(MODELS_DIR.glob("*/card.json"))]
    return [{**card, "status": known[card["id"]]} for card in cards]


def get_card(model):
    cards = {card["id"]: card for card in list_models()}
    if model not in cards:
        raise ValueError(f"Unknown model {model!r}. Choose from: {', '.join(cards)}")
    return cards[model]


def get_results(model):
    get_card(model)
    contributed = MODELS_DIR / model / "results.json"
    if contributed.exists():
        return load(contributed)
    return load(MODELS_DIR / f"{model.split('-')[0]}-results.json")["models"][model]


NAMED_FOR_START = {"cfb", "nfl"}  # a season is named for the year it starts here, and for the year it ends elsewhere

TENNIS = {"atp", "wta"}
ONE_YEAR = {"mlb", *TENNIS}  # a season fits in one calendar year


def current_season(league, day):
    if league in ONE_YEAR:
        return day.year + (league in TENNIS and (day.month, day.day) >= (12, 25))  # the first events start just before New Year
    return day.year + (day.month >= 7) - (league in NAMED_FOR_START)


def season_name(league, season):
    """Such as "2026-27", which means the same in every league. A baseball or tennis season fits in one year."""
    if league in ONE_YEAR:
        return str(season)
    opening = season - (league not in NAMED_FOR_START)
    return f"{opening}-{(opening + 1) % 100:02d}"


def start_time(starts_at, now):
    """The start in Eastern time, so that one moment gives one answer however it was written.

    Refuses times with no zone and games already under way.
    """
    start = datetime.fromisoformat(starts_at)
    if start.tzinfo is None:
        raise ValueError("starts_at needs a time zone, such as 2027-05-06T19:10:00-07:00.")
    if start <= now:
        raise ValueError("This model predicts games that have not started.")
    return start.astimezone(EASTERN)


def winner_prediction(card, league, start, now, home, away, p, spread, inputs, missing, warnings,
                      details=None):
    """A prediction in the shared format (public/schema/prediction.schema.json).

    `home` and `away` are (id, name). `p` is the home team's chance, and `spread`
    is its 80% range.
    """
    # Rounding must not turn a near-certain game into a certain one.
    p, low, high = (min(max(float(x), 0.001), 0.999) for x in (p, *spread))
    (home_id, home_name), (away_id, away_name) = home, away
    return {
        "schema_version": "0.1",
        "event": {
            "sport": card["sport"],
            "league": card["league"],
            "event_id": f"{league}-{start:%Y-%m-%dT%H%M}-{away_id}-{home_id}".lower(),
            "starts_at": start.isoformat(),
            "participants": [
                {"id": home_id, "name": home_name, "role": "home"},
                {"id": away_id, "name": away_name, "role": "away"},
            ],
        },
        "question": {"type": "winner", "text": "Who wins the game?"},
        "outcomes": [
            {"outcome": home_id, "probability": round(p, 3), "range_80": [round(low, 3), round(high, 3)]},
            {
                "outcome": away_id,
                "probability": round(1 - p, 3),
                "range_80": [round(1 - high, 3), round(1 - low, 3)],
            },
        ],
        "as_of": now.isoformat(timespec="seconds"),
        "model": {"id": card["id"], "version": card["version"]},
        "inputs": inputs,
        **({"details": details} if details else {}),
        "missing_inputs": missing,
        "warnings": warnings,
    }
