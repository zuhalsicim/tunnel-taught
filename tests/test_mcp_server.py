# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The MCP server through a real MCP client, connected in-process, with the stand-in judge."""
import asyncio
import time

from mcp import Client

from tunnel_taught import mcp_server
from tunnel_taught.pitcrew import judges, scripted


def session(test, budget=3, judge=None):
    async def run():
        async with Client(mcp_server.build(judge or judges.StandIn(), budget)) as client:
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
        official = [(await client.call_tool("official_score", {})).structured_content for _ in range(2)]
        return runs, official

    runs, official = session(test, budget=3)
    assert [r["ok"] for r in runs] == [True, True, True, False] and runs[2]["runs_left"] == 0
    assert official[0]["ok"] and not official[1]["ok"]


def test_the_official_score_is_for_the_best_practice_run_and_needs_one():
    async def test(client):
        early = (await client.call_tool("official_score", {})).structured_content
        drags = {}
        for tail in (1.5, 2.5, 4.4):
            drags[tail] = (await client.call_tool("practice_score", {"points": scripted.fairing(tail)})
                           ).structured_content["drag"]
        # The outline sent is not the one scored: in the exam the best practice run is.
        scored = (await client.call_tool("official_score", {"points": scripted.fairing(4.4)})).structured_content
        return early, drags, scored

    early, drags, scored = session(test, budget=3)
    assert not early["ok"] and "no practice run" in early["error"]
    best = min(drags, key=drags.get)
    assert scored["ok"] and scored["points"] == [list(p) for p in scripted.fairing(best)]


class Slow(judges.StandIn):
    """A judge that takes a moment, so that calls asked at once overlap."""

    def practice(self, task, points):
        time.sleep(0.05)
        return super().practice(task, points)


def test_runs_asked_at_once_cannot_pass_the_budget():
    async def test(client):
        points = scripted.fairing(2.0)
        calls = [client.call_tool("practice_score", {"points": points}) for _ in range(6)]
        return [answer.structured_content for answer in await asyncio.gather(*calls)]

    answers = session(test, budget=2, judge=Slow())
    assert sum(a["ok"] for a in answers) == 2


def test_free_scores_the_outline_sent():
    async def test(client):
        return (await client.call_tool("official_score", {"points": scripted.fairing(3.0)})).structured_content

    assert session(test, budget=None)["points"] == [list(p) for p in scripted.fairing(3.0)]


def test_a_broken_outline_is_refused_by_the_schema():
    async def test(client):
        return await client.call_tool("practice_score", {"points": [[0, 0], [1]]})

    assert session(test).is_error
