"""Start the MCP server the way an agent would, and call its tools."""

import asyncio
import json

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def _use_server():
    params = StdioServerParameters(command="nocap-sports")
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = {tool.name for tool in (await session.list_tools()).tools}
        card = await session.call_tool("get_model_card", {"model": "mlb-runs-starters"})
        late = await session.call_tool("predict_mlb_game", {
            "home": "Dodgers", "away": "Giants", "starts_at": "2026-04-01T19:10:00-07:00",
        })
        return tools, card.content[0].text, late.content[0].text


def test_agent_can_use_the_server():
    tools, card, late = asyncio.run(_use_server())
    assert tools == {"list_models", "get_model_card", "get_test_results", "predict_mlb_game"}
    assert json.loads(card)["id"] == "mlb-runs-starters"
    assert "have not started" in late
