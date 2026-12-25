"""MCP server that lets an agent use the models. Run with: nocap-sports"""

import functools

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from nocap.mlb import predictor

server = MCPServer(
    "nocap-sports",
    instructions=(
        "Open sports probability models with published test results. "
        "Covers pre-game win probability for Major League Baseball. "
        "Pass on a prediction's missing_inputs and warnings to the user."
    ),
)


def tool(title):
    """Register a read-only tool whose bad-request messages reach the agent."""

    def register(function):
        @functools.wraps(function)
        def wrapped(*args, **kwargs):
            try:
                return function(*args, **kwargs)
            except ValueError as error:
                raise ToolError(str(error)) from error

        annotations = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
        return server.tool(title=title, annotations=annotations)(wrapped)

    return register


@tool("List models")
def list_models() -> list[dict]:
    """List every model with its summary, test score, and baseline score. Lower log loss is better."""
    return [
        {
            "id": card["id"],
            "summary": card["summary"],
            "log_loss": card["evaluation"]["score"],
            "baseline_log_loss": card["evaluation"]["baseline"]["score"],
            "games_tested": card["evaluation"]["sample_size"],
            "default": card["id"] == predictor.DEFAULT,
        }
        for card in predictor.list_models()
    ]


@tool("Get a model card")
def get_model_card(model: str) -> dict:
    """Get one model's inputs, training period, data sources, test score, and known weaknesses."""
    return predictor.get_card(model)


@tool("Get test results")
def get_test_results(model: str) -> dict:
    """Get one model's scores by season, calibration table, and comparisons with the other models."""
    return predictor.get_results(model)


@tool("Predict an MLB game")
def predict_mlb_game(
    home: str,
    away: str,
    starts_at: str,
    home_starter: str | None = None,
    away_starter: str | None = None,
    model: str = predictor.DEFAULT,
) -> dict:
    """Estimate each team's chance of winning an MLB game that has not started.

    Teams and pitchers can be names, such as "Dodgers" or "Yoshinobu Yamamoto".
    starts_at is an ISO time with a time zone, such as 2027-04-01T19:10:00-07:00.
    Pass both starting pitchers when they are announced. Without them, the
    estimate is less accurate. Check that `inputs` in the reply names the
    pitchers you meant.
    """
    return predictor.predict_game(home, away, starts_at, home_starter, away_starter, model)


def main():
    server.run()


if __name__ == "__main__":
    main()
