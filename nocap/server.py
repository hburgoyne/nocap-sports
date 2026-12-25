"""Local MCP server. Run with: python -m nocap.server"""

import functools
import json
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from nocap.mlb import predictor

server = MCPServer(
    "nocap-sports",
    instructions=(
        "Open sports probability models with published test results. "
        "Covers pre-game win probability for Major League Baseball. "
        "Read a model's card before relying on it, and report the missing_inputs "
        "that come back with a prediction."
    ),
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)


def explain_errors(tool):
    """Send bad-request messages to the agent, so it can fix its call."""

    @functools.wraps(tool)
    def wrapped(*args, **kwargs):
        try:
            return tool(*args, **kwargs)
        except ValueError as error:
            raise ToolError(str(error)) from error

    return wrapped


@server.tool(title="List models", annotations=READ_ONLY)
def list_models() -> list[dict]:
    """List every model with its summary, test score, and baseline score. Lower log loss is better."""
    return [
        {
            "id": card["id"],
            "version": card["version"],
            "league": card["league"],
            "summary": card["summary"],
            "log_loss": card["evaluation"]["score"],
            "baseline_log_loss": card["evaluation"]["baseline"]["score"],
            "games_tested": card["evaluation"]["sample_size"],
            "default": card["id"] == predictor.DEFAULT,
        }
        for card in predictor.list_models()
    ]


@server.tool(title="Get a model card", annotations=READ_ONLY)
@explain_errors
def get_model_card(model: str) -> dict:
    """Get one model's inputs, training period, data sources, test results, and known weaknesses."""
    return predictor.get_card(model)


@server.tool(title="Get test results", annotations=READ_ONLY)
@explain_errors
def get_test_results(model: str) -> dict:
    """Get one model's scores by season, calibration table, and comparisons with the other models."""
    predictor.get_card(model)
    path = predictor.ROOT / "results" / "mlb-win-probability.json"
    return json.loads(path.read_text(encoding="utf-8"))["models"][model]


@server.tool(title="List MLB teams", annotations=READ_ONLY)
def list_mlb_teams() -> dict[str, str]:
    """List the team ids that predict_mlb_game accepts, with full team names."""
    return predictor.TEAM_NAMES


@server.tool(title="Find starting pitchers", annotations=READ_ONLY)
def find_starting_pitchers(name: str) -> list[dict]:
    """Find pitcher ids by full or partial name. Covers pitchers with recent major league starts."""
    return predictor.find_starters(name)


@server.tool(title="Predict an MLB game", annotations=READ_ONLY)
@explain_errors
def predict_mlb_game(
    home: str,
    away: str,
    starts_at: str,
    home_starter: str | None = None,
    away_starter: str | None = None,
    model: Literal[
        "mlb-runs-starters", "mlb-ensemble", "mlb-team-elo", "mlb-home-rate"
    ] = predictor.DEFAULT,
) -> dict:
    """Estimate each team's chance of winning an MLB game that has not started.

    Teams and pitchers are ids from list_mlb_teams and find_starting_pitchers.
    starts_at is an ISO time with a time zone, such as 2027-04-01T19:10:00-07:00.
    Look up and pass both starting pitchers when they are announced; without
    them the estimate is less accurate. Ratings do not include injuries,
    lineups, or results after the date shown in missing_inputs.
    """
    return predictor.predict_game(home, away, starts_at, home_starter, away_starter, model)


if __name__ == "__main__":
    server.run()
