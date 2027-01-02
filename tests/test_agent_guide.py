"""The guide that agents read must match the server and the published scores."""

import asyncio
import json
import re
from pathlib import Path

import pytest

from nocap import server
from nocap.catalog import MODELS_DIR

PUBLIC = Path(__file__).resolve().parents[1] / "public"
GUIDE = (PUBLIC / "agents.md").read_text(encoding="utf-8")
PAGES = {"guide": GUIDE, "llms.txt": (PUBLIC / "llms.txt").read_text(encoding="utf-8"),
         "how it works": (PUBLIC / "how-it-works" / "index.html").read_text(encoding="utf-8")}


def test_the_guide_names_every_tool_and_argument():
    rows = [line for line in GUIDE.splitlines() if line.startswith("| `")]
    for tool in asyncio.run(server.server.list_tools()):
        row = next(line for line in rows if f"`{tool.name}`" in line)
        for argument in tool.input_schema.get("properties", {}):
            assert f"`{argument}`" in row, f"{tool.name} {argument}"


@pytest.mark.parametrize("model", ["cbb-roster-ratings", "cfb-team-ratings", "nba-team-ratings", "nfl-injury-ratings",
                                   "nhl-team-ratings", "atp-player-ratings", "wta-player-ratings", "mlb-runs-starters"])
def test_how_often_our_favorites_won(model):
    results = json.loads((MODELS_DIR / f"{model.split('-')[0]}-results.json").read_text())["models"][model]
    found = results.get("unseen_seasons", results["overall"])
    assert re.search(rf"\| {found['accuracy']:.0%} \|.*\| {found['log_loss']:.4f} \|", GUIDE)
    for name, text in PAGES.items():
        assert f"{found['accuracy']:.0%}" in text, name
