# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The tunnel as an MCP server: the task, both judges, the board and the notes, for any MCP client.

  uv run --group agent python -m tunnel_taught.mcp_server                    # stdio, judges on this machine
  uv run --group agent python -m tunnel_taught.mcp_server --judge desk       # official score at the desk
  uv run --group agent python -m tunnel_taught.mcp_server --http --port 8765 # Streamable HTTP

A coding agent can sit the exam through it: the server keeps the exam's rules for the client it serves,
eight practice runs and one official score of the best of them, and refuses more in code (entry 23 of
DECISIONS.md). With `--free` it is a plain workbench without those limits."""
import argparse
import threading
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations
from pydantic import Field

from . import exam, tasks
from .pitcrew import judges, notes, tools
from .tasks import Task

TASK = Task()
Coordinate = Annotated[float, Field(allow_inf_nan=False)]
Point = Annotated[list[Coordinate], Field(min_length=2, max_length=2)]
Outline = Annotated[list[Point], Field(min_length=3, max_length=64,
                                       description="Corners of one closed outline, [[x, y], ...], in cargo diameters.")]


class Exam:
    """The exam's limits for one server process, which serves one client over stdio. The SDK runs plain
    tools in worker threads, so the check, the run and the count happen under one lock: two calls at once
    cannot both take the last run."""

    def __init__(self, budget: int | None):
        self.budget = budget
        self.practice = 0
        self.official = 0
        self.best: tuple[list, float] | None = None  # the outline of the best practice run and its drag
        self.lock = threading.Lock()

    def take_practice(self) -> str | None:
        if self.budget is not None and self.practice >= self.budget:
            return f"refused: all {self.budget} practice runs are used; ask for the official score"
        return None

    def take_official(self) -> str | None:
        if self.budget is not None and self.official >= 1:
            return "refused: the official score was given already"
        if self.budget is not None and self.best is None:
            return "refused: no practice run has gone through yet"
        return None

    def ran(self, points: list, result: dict) -> None:
        self.practice += exam.went_through_the_tunnel(result)
        if result.get("ok") and (self.best is None or result["drag"] < self.best[1]):
            self.best = (points, result["drag"])


def build(judge: judges.Judges, budget: int | None = exam.BUDGET) -> MCPServer:
    sitting = Exam(budget)
    server = MCPServer(
        "tunnel-taught",
        title="Tunnel-Taught wind tunnel",
        instructions=("Design one closed outline around the round cargo with the lowest drag. Read the task, try "
                      "outlines with practice_score, then ask official_score for your best one."),
    )
    read_only = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    @server.tool(annotations=read_only)
    def task() -> str:
        """The exam paper: the tunnel, the cargo, the rules for an outline and the answer format."""
        return exam.paper(TASK, exam.BUDGET if budget is None else budget)  # --free: the paper's usual eight

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
    def practice_score(points: Outline) -> dict[str, Any]:
        """Run the outline once in the quick practice tunnel (12 cells per cargo diameter). Returns its drag,
        area and length, or the rule it breaks. A refused outline costs no run."""
        outline = [list(p) for p in points]
        with sitting.lock:
            refusal = sitting.take_practice()
            if refusal:
                return {"ok": False, "error": refusal}
            result = judge.practice(TASK, outline)
            sitting.ran(outline, result)
            left = None if budget is None else budget - sitting.practice
        return {**{k: v for k, v in result.items() if k != "lift_mean"}, "runs_left": left}

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
    def official_score(points: Outline | None = None) -> dict[str, Any]:
        """The score that counts: 24 cells per diameter, curved walls, the mean of four grid positions and
        their spread. Slow. In the exam it is given once, for the outline of your best practice run, as the
        exam scores it; send no points. Only a server started with --free scores the points you send."""
        with sitting.lock:
            refusal = sitting.take_official()
            if refusal:
                return {"ok": False, "error": refusal}
            if budget is not None:
                outline = sitting.best[0]
            elif points is None:
                return {"ok": False, "error": "refused: send the outline to score"}
            else:
                outline = [list(p) for p in points]
            result = judge.official(TASK, outline)
            sitting.official += 1  # only measured outlines get here: the best practice run passed the rules
        return {**result, "points": outline}

    @server.tool(annotations=read_only)
    def board(limit: Annotated[int, Field(ge=1, le=30)] = 10) -> list[dict[str, Any]]:
        """The best designs of the first sitting, by official drag, with their outlines."""
        return tools.board_rows()[:limit]

    @server.tool(annotations=read_only)
    def search_notes(query: Annotated[str, Field(min_length=1, max_length=200)]) -> list[dict[str, str]]:
        """Search the project's decisions and notes. Returns the three best passages with their source."""
        return [{"source": p.source, "text": p.text} for _, p in notes.index().search(query, tools.SEARCHES)]

    @server.resource("tunnel://task", mime_type="text/plain", description="The exam paper.")
    def task_resource() -> str:
        return tasks.describe(TASK)

    @server.resource("tunnel://board", mime_type="application/json", description="The board of the first sitting.")
    def board_resource() -> list[dict[str, Any]]:
        return tools.board_rows()

    return server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--judge", choices=["local", "desk"], default="local")
    parser.add_argument("--device", default=None, help="for --judge local: cpu or cuda")
    parser.add_argument("--free", action="store_true", help="no exam limits")
    parser.add_argument("--http", action="store_true", help="Streamable HTTP instead of stdio")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    local = judges.Local(args.device)
    judge = judges.Split(local, judges.Desk()) if args.judge == "desk" else local
    server = build(judge, None if args.free else exam.BUDGET)
    if args.http:
        server.run("streamable-http", host="127.0.0.1", port=args.port)
    else:
        server.run()


if __name__ == "__main__":
    main()
