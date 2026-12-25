"""Connect to the MCP server the way agents do, locally and over the web."""

import asyncio
import json
import socket
import threading
import time
from contextlib import asynccontextmanager

import pytest
import uvicorn
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from nocap.server import app


@asynccontextmanager
async def local():
    async with stdio_client(StdioServerParameters(command="nocap-sports")) as streams:
        yield streams


@asynccontextmanager
async def hosted():
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    web = uvicorn.Server(uvicorn.Config(app, port=port, log_level="error"))
    thread = threading.Thread(target=web.run)
    thread.start()
    while not web.started:
        time.sleep(0.05)
    try:
        async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as streams:
            yield streams
    finally:
        web.should_exit = True
        thread.join()


async def _use(connect):
    async with connect() as (read, write, *_), ClientSession(read, write) as session:
        await session.initialize()
        tools = {tool.name for tool in (await session.list_tools()).tools}
        card = await session.call_tool("get_model_card", {"model": "mlb-runs-starters"})
        late = await session.call_tool("predict_mlb_game", {
            "home": "Dodgers", "away": "Giants", "starts_at": "2026-04-01T19:10:00-07:00",
        })
        return tools, card.content[0].text, late.content[0].text


@pytest.mark.parametrize("connect", [local, hosted])
def test_agent_can_use_the_server(connect, capfd):
    tools, card, late = asyncio.run(_use(connect))
    assert tools == {"list_models", "get_model_card", "get_test_results", "predict_mlb_game"}
    assert json.loads(card)["id"] == "mlb-runs-starters"
    assert "have not started" in late

    log = capfd.readouterr().err
    assert "tool=predict_mlb_game outcome=refused" in log
    assert "Dodgers" not in log
