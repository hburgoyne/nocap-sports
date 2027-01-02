import copy
import json
from datetime import datetime
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "public" / "schema"
EXAMPLES = sorted((ROOT / "examples").glob("*.json"))
CARDS = sorted((ROOT / "nocap" / "models").glob("*/card.json"))


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validator(name):
    return Draft202012Validator(load(SCHEMAS / f"{name}.schema.json"))


@pytest.mark.parametrize("name", ["prediction", "model-card"])
def test_schema_is_valid(name):
    Draft202012Validator.check_schema(load(SCHEMAS / f"{name}.schema.json"))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_example_is_a_sound_prediction(path):
    prediction = load(path)
    validator("prediction").validate(prediction)

    assert sum(o["probability"] for o in prediction["outcomes"]) == pytest.approx(1)
    for o in prediction["outcomes"]:
        assert o["range_80"][0] <= o["probability"] <= o["range_80"][1]

    as_of = datetime.fromisoformat(prediction["as_of"])
    for item in prediction.get("evidence", []):
        assert datetime.fromisoformat(item["observed_at"]) <= as_of


@pytest.mark.parametrize("path", CARDS, ids=lambda p: p.parent.name)
def test_model_card_is_sound(path):
    card = load(path)
    validator("model-card").validate(card)
    assert card["id"] == path.parent.name
    # Walk-forward models are refitted each season, so their published weights
    # can overlap the test period. test_no_future_information covers those.
    if card["evaluation"]["method"] == "holdout":
        assert card["training_period"]["end"] < card["evaluation"]["test_period"]["start"]
    assert card["evaluation"]["score"] <= card["evaluation"]["baseline"]["score"]


def test_every_model_has_one_sound_status():
    from nocap import catalog

    known = catalog.statuses()
    assert set(known) == {path.parent.name for path in CARDS}
    for card in catalog.list_models():
        validator("model-card").validate(card)
        assert (card["status"]["status"] == "deprecated") <= ("reason" in card["status"])
    for league in ("atp", "cbb", "cfb", "mlb", "nba", "nfl", "nhl", "wta"):
        ours = [about["status"] for model, about in known.items() if model.startswith(league)]
        assert ours.count("primary") == 1 and ours.count("proposed") <= 5


def test_a_deprecated_model_stops_after_its_last_day():
    from datetime import date

    from nocap.catalog import runs_on

    assert runs_on("cbb-team-ratings", date(2027, 4, 30)) and not runs_on("cbb-team-ratings", date(2027, 5, 1))
    assert runs_on("cbb-roster-ratings", date(2030, 1, 1)) and not runs_on("mlb-team-elo", date(2026, 12, 28))


def test_cards_link_to_a_real_experiment_log():
    """A model's card must lead to what was tried for it."""
    for path in CARDS:
        log = load(path).get("experiments")
        if log:
            assert (ROOT / log.split("/main/")[1]).exists()


@pytest.mark.parametrize("page", ["README.md", "public/receipts/index.html"])
def test_page_shows_the_published_scores(page):
    text = (ROOT / page).read_text(encoding="utf-8")
    ours = [path for path in CARDS if load(path)["author"]["name"] == "No Cap"]
    for card in map(load, ours):
        results = load(ROOT / card["evaluation"]["details"])["models"][card["id"]]
        unseen = results.get("unseen_seasons", results["overall"])  # the fairer score leads on both pages
        if card["id"].endswith("-coin-flip"):  # ln 2 is 0.69315 in the files, and 0.6931 to four places
            assert "0.6931" in text
            continue
        assert f"{unseen['log_loss']:.4f}" in text
        assert page != "README.md" or f"{card['evaluation']['score']:.4f}" in text


def test_rejects_bad_predictions():
    good = load(ROOT / "examples" / "count.json")
    check = validator("prediction")

    no_time = copy.deepcopy(good)
    del no_time["as_of"]
    assert not check.is_valid(no_time)

    no_stat = copy.deepcopy(good)
    del no_stat["question"]["stat"]
    assert not check.is_valid(no_stat)

    impossible = copy.deepcopy(good)
    impossible["outcomes"][0]["probability"] = 1.2
    assert not check.is_valid(impossible)
