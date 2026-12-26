"""MCP server that lets an agent use the models.

Run it locally with: nocap-sports. The hosted version serves `app`, from api/index.py.
"""

import functools
import sys

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from nocap import catalog
from nocap.cbb import predictor as cbb
from nocap.mlb import predictor as mlb

server = MCPServer(
    "nocap-sports",
    log_level="WARNING",  # at INFO, the library logs error messages that repeat the request
    instructions=(
        "Open sports probability models with published test results. "
        "Covers pre-game win probability for Major League Baseball and Division I "
        "men's college basketball. "
        "Always give the probability with its range_80, which says how well the probability "
        "is known, not how the game will go. Pass on missing_inputs and warnings too."
    ),
)


def tool(title):
    """Register a read-only tool whose bad-request messages reach the agent."""

    def register(function):
        @functools.wraps(function)
        def wrapped(*args, **kwargs):
            outcome = "failed"
            try:
                result = function(*args, **kwargs)
                outcome = "ok"
                return result
            except ValueError as error:
                outcome = "refused"
                raise ToolError(str(error)) from error
            finally:  # record that a tool was used, never what was asked
                print(f"tool={function.__name__} outcome={outcome}", file=sys.stderr)

        annotations = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
        return server.tool(title=title, annotations=annotations)(wrapped)

    return register


@tool("List models")
def list_models() -> list[dict]:
    """List every model with its summary, test score, and baseline score.

    Lower log loss is better. Compare it only within a sport.
    """
    return [
        {
            "id": card["id"],
            "summary": card["summary"],
            "log_loss": card["evaluation"]["score"],
            "baseline_log_loss": card["evaluation"]["baseline"]["score"],
            "games_tested": card["evaluation"]["sample_size"],
            "default": card["id"] in (mlb.DEFAULT, cbb.DEFAULT),
        }
        for card in catalog.list_models()
    ]


@tool("Get a model card")
def get_model_card(model: str) -> dict:
    """Get one model's inputs, training period, data sources, test score, and known weaknesses."""
    return catalog.get_card(model)


@tool("Get test results")
def get_test_results(model: str) -> dict:
    """Get one model's scores by season, calibration table, and comparisons with other models."""
    return catalog.get_results(model)


@tool("Predict an MLB game")
def predict_mlb_game(
    home: str,
    away: str,
    starts_at: str,
    home_starter: str | None = None,
    away_starter: str | None = None,
    model: str = mlb.DEFAULT,
) -> dict:
    """Estimate each team's chance of winning an MLB game that has not started.

    Teams and pitchers can be names, such as "Dodgers" or "Yoshinobu Yamamoto".
    starts_at is an ISO time with a time zone, such as 2027-05-06T19:10:00-07:00.
    Pass both starting pitchers when they are announced. Without them, the
    estimate is less accurate. Check that `inputs` in the reply names the
    pitchers you meant. This tool does not check that the game is on the schedule.

    Each outcome has a probability, which is the best single answer, and a
    range_80: about an 80% chance that the true probability is inside it. Report
    both, as in "65%, likely between 56% and 73%". Another forecast inside the
    range does not clearly disagree. A narrow range does not make a win more
    certain. The range depends on the date and on
    whether starters are named, not on which teams play. It leaves out one-game
    news such as a late injury.
    """
    return mlb.predict_game(home, away, starts_at, home_starter, away_starter, model)


@tool("Predict a college basketball game")
def predict_college_basketball_game(
    home: str, away: str, starts_at: str, neutral_site: bool = False
) -> dict:
    """Estimate each team's chance of winning a men's Division I college basketball game that has not started.

    Teams are school names, such as "Duke" or "Miami (OH)". Check that the names
    in the reply are the schools you meant. starts_at is an ISO time with a time
    zone, such as 2027-01-16T18:00:00-05:00. Set neutral_site to true when neither
    team is at home, as in most tournaments. Ratings update each morning in
    season. This tool does not check that the game is on the schedule.

    Each outcome has a probability, which is the best single answer, and a
    range_80: about an 80% chance that the true probability is inside it. Report
    both, as in "65%, likely between 52% and 76%". Another forecast inside the
    range does not clearly disagree. A narrow range does not make a win more
    certain. The range depends on the matchup: it is narrow for teams that share
    many opponents, and wide early in the season or between teams from separate
    conferences. It leaves out one-game news such as an injury.
    """
    return cbb.predict_game(home, away, starts_at, neutral_site)


# Each request stands alone, so any copy of the hosted server can answer it. The
# host check only protects servers running on a user's own machine.
app = server.streamable_http_app(
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


def main():
    server.run()


if __name__ == "__main__":
    main()
