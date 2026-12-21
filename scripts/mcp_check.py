# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The MCP server as a client sees it: started over stdio, asked for its tools, made to sit the exam.

  uv run --group agent python scripts/mcp_check.py > results/break/mcp_check.json

Eight practice runs of the fairing with four tail lengths, twice each, the official score of the best, and
one more of each, which the server must refuse. Practice runs on this machine's card, the official score
at the desk."""
import asyncio
import json
import sys
from datetime import UTC, datetime

from mcp import Client, StdioServerParameters

from tunnel_taught.pitcrew import scripted

TAILS = (1.5, 2.5, 3.5, 4.4)


async def main() -> dict:
    server = StdioServerParameters(command=sys.executable,
                                   args=["-m", "tunnel_taught.mcp_server", "--judge", "desk", "--device", "cuda"])
    async with Client(server) as client:
        tools = sorted(tool.name for tool in (await client.list_tools()).tools)
        runs = []
        for tail in TAILS * 2:
            answer = (await client.call_tool("practice_score", {"points": scripted.fairing(tail)})).structured_content
            runs.append({"tail": tail, **answer})
        best = min((r for r in runs if r.get("ok")), key=lambda r: r["drag"])
        official = (await client.call_tool("official_score", {}))  # the server scores the best run
        ninth = (await client.call_tool("practice_score", {"points": scripted.fairing(2.0)})).structured_content
        second = (await client.call_tool("official_score", {})).structured_content
    return {"date": datetime.now(UTC).strftime("%Y-%m-%d"), "tools": tools, "practice": runs,
            "best_tail": best["tail"], "official": official.structured_content,
            "ninth_practice": ninth, "second_official": second}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(main()), indent=1))
