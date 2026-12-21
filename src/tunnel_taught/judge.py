# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The two judges. A designer may call the practice judge while searching; only the official score counts.

One run of the tunnel depends a little on where the body happens to sit on the grid. The official judge
therefore runs every shape at several grid positions on a finer grid and reports the mean and the spread.
Where the positions disagree by more than a little, the mean is no measurement, and the judge gives none.
The settings and the measurements behind them are entries 8 and 16 of DECISIONS.md."""
from tunnel_taught import tunnel
from tunnel_taught.geometry import Offset, Polygon
from tunnel_taught.tasks import Task

# The judge that measures now. The first sitting was judged by version 1; what changed, and why every one
# of its outlines was measured again, is entry 16 of DECISIONS.md. A score names the version that gave it.
VERSION = 2
# Positions of the body on the grid, in cells: spread evenly over one cell in both directions.
POSITIONS: tuple[Offset, ...] = ((0.0, 0.0), (0.5, 0.5), (0.25, 0.75), (0.75, 0.25))
# The practice judge is the tunnel of the web page: same grid, same walls, one position.
PRACTICE_CELLS, PRACTICE_WALLS = 12, "staircase"
OFFICIAL_CELLS, OFFICIAL_WALLS = 24, "curved"
# The largest spread between the grid positions, as a part of their mean, that still makes a score.
AGREEMENT = 0.05


def practice(task: Task, shapes: list[Polygon | None], device: str | None = None) -> list[dict]:
    """One quick run per shape. Good enough to search with, not to rank with."""
    return tunnel.simulate(task, shapes, PRACTICE_CELLS, PRACTICE_WALLS, device)


def official(
    task: Task, shapes: list[Polygon | None], device: str | None = None, cells: int = OFFICIAL_CELLS
) -> list[dict]:
    """The score that counts: the mean drag over all grid positions. The spread (largest minus smallest
    run) says how far apart two scores have to be before one shape can be called better. A shape whose
    spread is more than AGREEMENT of the mean gets no score: its runs are still in the result."""
    runs = [tunnel.simulate(task, shapes, cells, OFFICIAL_WALLS, device, position) for position in POSITIONS]
    results = []
    for per_position in zip(*runs, strict=True):
        failed = next((run for run in per_position if not run["ok"]), None)
        if failed:
            results.append(failed)
            continue
        drags = [run["drag"] for run in per_position]
        mean, spread = sum(drags) / len(drags), max(drags) - min(drags)
        if spread > AGREEMENT * mean:
            results.append({"ok": False, "error": "the grid positions disagree about this shape",
                            "drag_by_position": drags})
            continue
        first = per_position[0]
        results.append({"ok": True, "drag": mean, "spread": spread, "drag_by_position": drags,
                        "area": first["area"], "length": first["length"], "n": cells, "walls": OFFICIAL_WALLS})
    return results
