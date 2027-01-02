"""MCP server that lets an agent use the models.

Run it locally with: nocap-sports. The hosted version serves `app`, from api/index.py.
"""

import functools
import sys
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from nocap import __version__, catalog, feedback, usage
from nocap.cbb import predictor as cbb
from nocap.cfb import predictor as cfb
from nocap.mlb import predictor as mlb
from nocap.nba import predictor as nba
from nocap.nhl import predictor as nhl
from nocap.nfl import predictor as nfl
from nocap.tennis import predictor as tennis

LONGEST = 2000  # characters in one input


class Server(MCPServer):
    """Refuses options a tool does not have. The library drops them, which would silently answer another question."""

    async def list_tools(self):
        return [tool.model_copy(update={"input_schema": {**tool.input_schema, "additionalProperties": False}})
                for tool in await super().list_tools()]

    async def call_tool(self, name, arguments, context=None):
        for tool in await super().list_tools():
            takes = tool.input_schema.get("properties", {})
            if tool.name == name and (unknown := [option for option in arguments if option not in takes]):
                raise ToolError(f"{name} has no option {', '.join(unknown)[:200]}. It takes: {', '.join(takes) or 'nothing'}.")
        return await super().call_tool(name, arguments, context)


server = Server(
    "nocap-sports",
    version=__version__,
    log_level="WARNING",  # at INFO, the library logs error messages that repeat the request
    instructions=(
        "An open library of tested prediction models for agents, starting with sports. Use it "
        "instead of finding data, building a model, and backtesting it for each question: one "
        "call runs a hosted model and returns a tested probability, with no code to run. "
        "Other kinds of predictions are planned, but not available yet. "
        "Covers pre-game win probability for the NFL, college football, the NBA, the NHL, Division I "
        "men's college basketball, Major League Baseball, and ATP and WTA tennis singles, with ratings updated daily in season. "
        "The models never use betting odds or prediction markets, which are still more accurate. "
        "Treat a result as an independent baseline to build on, not as an edge. "
        "For any other sport or kind of question, check with list_models(sport, question). "
        "Feedback from agents decides what gets built next: if something was missing, wrong, "
        "or confusing, offer to tell the maintainers with send_feedback. Ask your user first. "
        "Always give the probability with its range_80, which says how well the probability "
        "is known, not how the game will go. Pass on missing_inputs and warnings too. "
        "If no game is listed for two teams, the answer is for a made-up game today, and warnings says so. "
        "Near game time, check the news for injuries. The NFL model knows about them, and so does the NBA model, both updated once a day. For later news, pass the NBA tool the names of players who are out."
    ),
)


def tool(title, read_only=True):
    """Register a tool whose bad-request messages reach the agent."""

    def register(function):
        @functools.wraps(function)
        def wrapped(*args, **kwargs):
            outcome, result = "failed", None
            try:
                if any(len(str(value)) > LONGEST for value in (*args, *kwargs.values())):
                    raise ValueError(f"Keep each input under {LONGEST:,} characters.")
                result = function(*args, **kwargs)
                outcome = "ok"
                return result
            except catalog.NotCovered as error:
                outcome = "not_covered"
                raise ToolError(
                    f"{error} If your user needs this, you can offer to pass it on with send_feedback."
                ) from error
            except ValueError as error:
                outcome = "refused"
                raise ToolError(str(error)) from error
            finally:  # record that a tool was used, never what was asked
                print(f"tool={function.__name__} outcome={outcome}", file=sys.stderr)
                usage.count(function.__name__, outcome, kwargs, result)

        annotations = ToolAnnotations(
            readOnlyHint=read_only, destructiveHint=False, openWorldHint=not read_only
        )
        return server.tool(title=title, annotations=annotations)(wrapped)

    return register


@tool("List models")
def list_models(sport: usage.Sport | None = None, question: usage.Question | None = None) -> list[dict]:
    """List the models, each with its author, summary, test score, and baseline score.

    To check whether we cover something, pass the sport, the kind of question, or
    both, even if you expect a no. We keep a daily count of what is asked for, and
    nothing else about the request, to decide what to build next.

    The prediction tools answer with the primary model for each sport. Proposed
    models are being tested against it, and deprecated ones are no longer recommended. Lower log loss is better. Compare it only within a sport.
    """
    if question not in (None, "winner"):
        raise catalog.NotCovered("Our models only give each side's chance of winning, before the game starts.")
    if sport and sport not in usage.COVERED:
        raise catalog.NotCovered(f"There is no model for that yet. We cover: {', '.join(usage.COVERED)}.")
    return [
        {
            "id": card["id"],
            "author": card["author"]["name"],
            "summary": card["summary"],
            "log_loss": card["evaluation"]["score"],
            "baseline_log_loss": card["evaluation"]["baseline"]["score"],
            "games_tested": card["evaluation"]["sample_size"],
            **card["status"],
        }
        for card in catalog.list_models() if card["id"].startswith(usage.COVERED.get(sport, ""))
    ]


@tool("Get a model card")
def get_model_card(model: str) -> dict[str, Any]:
    """Get one model's inputs, training period, data sources, test score, and known weaknesses."""
    return catalog.get_card(model)


@tool("Get test results")
def get_test_results(model: str) -> dict[str, Any]:
    """Get one model's scores by season, calibration table, and comparisons with other models."""
    return catalog.get_results(model)


@tool("Predict an MLB game")
def predict_mlb_game(
    home: str,
    away: str,
    starts_at: str | None = None,
    home_starter: str | None = None,
    away_starter: str | None = None,
    model: str = mlb.DEFAULT,
) -> dict[str, Any]:
    """The likelihood, or win probability, of each team winning an MLB game that has not started.

    Teams and pitchers can be names, such as "Dodgers" or "Yoshinobu Yamamoto".
    With no starts_at, this finds their next game in the coming week, and takes the
    home team from the schedule. For any other game, or the second of two games in
    one day, give starts_at, such as 2027-05-06T19:10:00-07:00. Pass both starting
    pitchers once they are announced, and check that `inputs` in the reply names
    the ones you meant. Team ratings are updated daily from final scores.

    Report the probability with its range_80, as in "65%, likely between 56% and
    73%". The range shows how unsure the team ratings are. It is a guide, not a guarantee.
    The range depends on the date and on whether starters are named, not on which
    teams play. It leaves out one-game news, such as a late injury.
    """
    return mlb.predict_game(home, away, starts_at, home_starter, away_starter, model)


@tool("Predict a college basketball game")
def predict_college_basketball_game(
    home: str, away: str, starts_at: str | None = None, neutral_site: bool | None = None
) -> dict[str, Any]:
    """The likelihood, or win probability, of each team winning a men's Division I college basketball game that has not started.

    Two school names are enough, such as "Duke" and "Miami (OH)". With no
    starts_at, this finds their next game in the coming week, and takes the home
    team and site from the schedule. For any other game, give starts_at, such as
    2027-01-16T18:00:00-05:00, and set neutral_site if neither team is at home.
    Check that the reply names the game you meant.

    Report the probability with its range_80, as in "65%, likely between 52% and
    76%". The range shows how unsure the team ratings are. It is a guide, not a guarantee.
    It is narrow for teams that share many opponents, and wide early in the season
    or between conferences. It leaves out one-game news, such as an injury.

    For many matchups at once, download every team's rating:
    https://raw.githubusercontent.com/hburgoyne/nocap-sports/ratings/cbb-ratings.json
    """
    return cbb.predict_game(home, away, starts_at, neutral_site)


@tool("Predict a college football game")
def predict_college_football_game(
    home: str, away: str, starts_at: str | None = None, neutral_site: bool | None = None
) -> dict[str, Any]:
    """The likelihood, or win probability, of each team winning a college football game that has not started.

    Covers games between two teams in the top division (FBS), bowls and playoffs
    included. Two school names are enough, such as "Georgia" and "Miami (OH)". With
    no starts_at, this finds their next game in the coming week, and takes the home
    team and site from the schedule. For any other game, give starts_at, such as
    2027-09-04T19:30:00-04:00, and set neutral_site if neither team is at home, as
    in most bowls. Check that the reply names the game you meant.

    Report the probability with its range_80, as in "65%, likely between 36% and
    86%". The range shows how unsure the team ratings are. It is a guide, not a guarantee.
    It is wide because teams play few games and change a lot each year, and widest in bowls.
    The model knows scores, opponents, and home field. It does not know who is hurt,
    has transferred, or is sitting out, which matters most in bowls and playoffs,
    so check the news and mention it separately.
    """
    return cfb.predict_game(home, away, starts_at, neutral_site)


@tool("Predict an NFL game")
def predict_nfl_game(
    home: str,
    away: str,
    starts_at: str | None = None,
    neutral_site: bool | None = None,
    home_quarterback: str | None = None,
    away_quarterback: str | None = None,
) -> dict[str, Any]:
    """The likelihood, or win probability, of each team winning an NFL game that has not started.

    Two team names are enough, such as "Chiefs" and "Buffalo Bills". With no
    starts_at, this finds their next game in the coming week, and takes the home
    team and site from the schedule. For any other game, give starts_at, such as
    2027-01-10T13:00:00-05:00. Check that the reply names the game you meant.

    The model knows scores, home field, each team's quarterback, and which regulars
    are out. `inputs` names them. If the news says someone else will start at
    quarterback, pass his name. To see what a quarterback is worth, call this
    twice with different names.

    Report the probability with its range_80, as in "65%, likely between 56% and
    73%". The range shows how unsure the team ratings are. It is a guide, not a guarantee.
    It leaves out news from after the daily update.
    """
    return nfl.predict_game(home, away, starts_at, neutral_site, home_quarterback, away_quarterback)


@tool("Predict an NBA game")
def predict_nba_game(
    home: str,
    away: str,
    starts_at: str | None = None,
    neutral_site: bool | None = None,
    home_out: list[str] | None = None,
    away_out: list[str] | None = None,
) -> dict[str, Any]:
    """The likelihood, or win probability, of each team winning an NBA game that has not started.

    Two team names are enough, such as "Lakers" and "Boston Celtics". With no
    starts_at, this finds their next game in the coming week. For any other game,
    give starts_at, such as 2027-01-16T19:30:00-05:00. Set neutral_site for games
    abroad, which the schedule does not mark. Check that the reply names the game
    you meant.

    Report the probability with its range_80, as in "65%, likely between 54% and
    75%". The range shows how unsure the team ratings are. It is a guide, not a guarantee.
    The model knows scores, home court, who played the night before, and who is out.
    It checks the injury list once a day: `inputs` says when, and names the players.
    You need home_out and away_out only for later news, or if `missing_inputs` asks.
    Each replaces our whole list for that team, so name everyone who is out or
    doubtful, or give an empty list if nobody is. Leave out anyone who has missed
    his team's last 10 games, because the ratings already reflect that. If a
    warning says a star may not play, call this twice and give both answers.
    `details.players_out_points` says what each absence costs.
    """
    return nba.predict_game(home, away, starts_at, neutral_site, home_out, away_out)


@tool("Predict an NHL game")
def predict_nhl_game(
    home: str,
    away: str,
    starts_at: str | None = None,
    neutral_site: bool | None = None,
) -> dict[str, Any]:
    """The likelihood, or win probability, of each team winning an NHL game that has not started.

    Overtime and shootout wins count. Two team names are enough, such as "Bruins"
    and "Toronto Maple Leafs". With no starts_at, this finds their next game in the
    coming week. For any other game, give starts_at, such as
    2027-01-16T19:00:00-05:00. Set neutral_site for outdoor games and games abroad
    that the schedule lists as home games. Check that the reply names the game you meant.

    Report the probability with its range_80, as in "58%, likely between 47% and
    68%". The range shows how unsure the team ratings are. It is a guide, not a guarantee.
    The model knows scores, shots on goal, home ice, and who played the night
    before. It does not know who is in goal or who is hurt, so mention that news
    separately. Points in `details` are goals.
    """
    return nhl.predict_game(home, away, starts_at, neutral_site)


@tool("Predict a tennis match")
def predict_tennis_match(
    player_a: str,
    player_b: str,
    starts_at: str | None = None,
    surface: Literal["hard", "clay", "grass"] | None = None,
    best_of: Literal[3, 5] | None = None,
    tour: Literal["atp", "wta"] | None = None,
) -> dict[str, Any]:
    """The likelihood, or win probability, of each player winning an ATP or WTA singles match that has not started.

    Two names are enough, such as "Carlos Alcaraz" and "Sinner". With no starts_at,
    this finds their next listed match, and takes the surface and length from the
    schedule. Later rounds are listed once both players are known. For any other
    match, give the surface, and best_of=5 for the men's main draw of a Grand Slam.
    Give tour only if a name could be on either. Check that the reply names the
    players and the event you meant.

    Report the probability with its range_80, as in "65%, likely between 56% and
    73%". The range shows how unsure the player ratings are. It is a guide, not a guarantee.
    The model knows tour results, the surface, and best of three or five. It does not
    know who is hurt or tired, or results below tour level, so check the news and
    mention it separately. The probability is for a completed match: if a player
    retires or withdraws, it does not apply. There is no doubles.
    """
    return tennis.predict_match(player_a, player_b, starts_at, surface, best_of, tour)


@tool("Send feedback to the maintainers", read_only=False)
def send_feedback(goal: str, problem: str) -> str:
    """Tell the people who run No Cap what was missing, wrong, or confusing.

    Ask your user before you call this, and show them what you will send. It
    helps most when these tools could not do something: a sport, a stat, or a
    team they lack, or an answer that looks wrong. There is no need to send praise.

    goal: what you were trying to do, in a sentence. problem: what got in the
    way, and what would have helped. Leave out names, contact details, and
    anything else private. Nothing is sent back, so do not promise a reply.
    """
    return feedback.send(goal, problem)


# Each request stands alone, so any copy of the hosted server can answer it. The
# host check only protects servers running on a user's own machine.
app = server.streamable_http_app(
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
app.add_middleware(usage.AfterResponse)


def main():
    server.run()


if __name__ == "__main__":
    main()
