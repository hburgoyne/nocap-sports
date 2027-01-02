"""Connect to the MCP server the way agents do, locally and over the web."""

import asyncio
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from nocap import __version__


@pytest.fixture(scope="module")
def web(tmp_path_factory):
    """The hosted app in its own process: its address and its log file."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    log = tmp_path_factory.mktemp("web") / "log.txt"
    command = [sys.executable, "-m", "uvicorn", "nocap.server:app", "--port", str(port)]
    with log.open("w") as output, subprocess.Popen(command, stderr=output, stdout=output) as server:
        while "startup complete" not in log.read_text():
            assert server.poll() is None, log.read_text()
            time.sleep(0.05)
        yield f"http://127.0.0.1:{port}/mcp", log
        server.terminate()


def use(connection, work):
    async def run():
        async with connection as (read, write, *_), ClientSession(read, write) as session:
            await session.initialize()
            return await work(session)

    return asyncio.run(run())


@pytest.mark.parametrize("where", ["local", "hosted"])
def test_agent_can_use_the_server(where, web):
    async def work(session):
        tools = (await session.list_tools()).tools
        assert all(tool.output_schema for tool in tools)
        assert session.server_info.version
        tools = {tool.name for tool in tools}
        card = await session.call_tool("get_model_card", {"model": "mlb-runs-starters"})
        late = await session.call_tool("predict_mlb_game", {
            "home": "Dodgers", "away": "Giants", "starts_at": "2026-04-01T19:10:00-07:00",
        })
        assert card.structured_content["id"] == "mlb-runs-starters"
        return tools, card.content[0].text, late.content[0].text

    if where == "local":
        connection = stdio_client(StdioServerParameters(command="nocap-sports"))
    else:
        connection = streamable_http_client(web[0])
    tools, card, late = use(connection, work)
    assert tools == {"list_models", "get_model_card", "get_test_results", "predict_mlb_game",
                     "predict_college_basketball_game", "predict_college_football_game", "predict_nba_game", "predict_nfl_game", "predict_nhl_game", "predict_tennis_match", "send_feedback"}
    assert json.loads(card)["id"] == "mlb-runs-starters"
    assert "have not started" in late


def test_unknown_options_are_refused(web):
    async def work(session):
        tools = (await session.list_tools()).tools
        assert all(tool.input_schema["additionalProperties"] is False for tool in tools)
        return [await session.call_tool("predict_nba_game", {"home": "Lakers", "away": "Celtics", **more})
                for more in ({"neutral": True}, {"starts_at": "x" * 3000})]

    typo, long = use(streamable_http_client(web[0]), work)
    assert typo.is_error and "no option neutral" in typo.content[0].text and "neutral_site" in typo.content[0].text
    assert long.is_error and len(long.content[0].text) < 200


def test_log_records_use_but_not_questions(web):
    async def work(session):
        await session.call_tool("get_model_card", {"model": "secret-question"})

    use(streamable_http_client(web[0]), work)
    log = web[1].read_text()
    assert "tool=get_model_card outcome=refused" in log
    assert "secret-question" not in log


def test_the_server_starts_without_the_development_packages():
    code = "import sys; sys.modules['pandas'] = None; import nocap.server"  # the host installs only what pyproject.toml requires
    subprocess.run([sys.executable, "-c", code], check=True)


def test_registry_listing_matches_the_server():
    listing = json.loads((Path(__file__).parents[1] / "server.json").read_text())
    assert listing["version"] == __version__
    assert len(listing["description"]) <= 100  # the registry's limit
