"""Start the MCP server the way an agent would, and call its tools."""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


async def _use_server():
    params = StdioServerParameters(command=sys.executable, args=["-m", "nocap.server"], cwd=ROOT)
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = {tool.name for tool in (await session.list_tools()).tools}
        good = await session.call_tool("predict_mlb_game", {
            "home": "LAN", "away": "SFN", "starts_at": "2099-04-01T19:10:00-07:00",
        })
        bad = await session.call_tool("get_model_card", {"model": "nope"})
        return tools, good, bad


def test_agent_can_use_the_server():
    tools, good, bad = asyncio.run(_use_server())
    assert tools == {
        "list_models", "get_model_card", "get_test_results",
        "list_mlb_teams", "find_starting_pitchers", "predict_mlb_game",
    }
    prediction = json.loads(good.content[0].text)
    assert prediction["model"]["id"] == "mlb-runs-starters"
    assert "Choose from" in bad.content[0].text
