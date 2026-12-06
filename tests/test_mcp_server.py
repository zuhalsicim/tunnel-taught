"""The MCP server through a real MCP client, connected in-process, with the stand-in judge."""
import asyncio

from mcp import Client

from tunnel_taught import mcp_server
from tunnel_taught.pitcrew import judges, scripted


def session(test, budget=3):
    async def run():
        async with Client(mcp_server.build(judges.StandIn(), budget)) as client:
            return await test(client)

    return asyncio.run(run())


def test_the_server_offers_the_task_both_judges_the_board_and_the_notes():
    async def test(client):
        names = {tool.name for tool in (await client.list_tools()).tools}
        resources = {str(r.uri) for r in (await client.list_resources()).resources}
        paper = await client.call_tool("task", {})
        return names, resources, paper.content[0].text

    names, resources, paper = session(test)
    assert names == {"task", "practice_score", "official_score", "board", "search_notes"}
    assert resources == {"tunnel://task", "tunnel://board"}
    assert "Answer with JSON only" in paper


def test_the_exam_limits_hold_for_a_client():
    async def test(client):
        points = scripted.fairing(2.0)
        runs = [(await client.call_tool("practice_score", {"points": points})).structured_content for _ in range(4)]
        official = [(await client.call_tool("official_score", {"points": points})).structured_content for _ in range(2)]
        return runs, official

    runs, official = session(test, budget=3)
    assert [r["ok"] for r in runs] == [True, True, True, False] and runs[2]["runs_left"] == 0
    assert official[0]["ok"] and not official[1]["ok"]


def test_a_broken_outline_is_refused_by_the_schema():
    async def test(client):
        return await client.call_tool("practice_score", {"points": [[0, 0], [1]]})

    assert session(test).is_error
