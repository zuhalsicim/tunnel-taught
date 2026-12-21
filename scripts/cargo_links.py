# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Can air pass through the cargo? A link between two fluid cells is cut where it crosses the outline of a
body, but the cargo's circles are not tested for such links (`geometry.wall_distances`). This looks for them
on the grids the judges use, over the standard tunnel and the tasks drawn after it, and measures how deep
the deepest one goes into a circle.

  python scripts/cargo_links.py > results/cargo_links.json

A link whose two ends lie outside a circle can only cut a cap off it. The cap is deepest for a diagonal link
with both ends on the circle, so its depth has a bound that depends on the grid and on the circle alone. The
bound for the smallest cargo among the tasks is printed next to what was found.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from run_exam import exam_tasks  # noqa: E402

from tunnel_taught import geometry, judge  # noqa: E402
from tunnel_taught.geometry import CX, CY, Offset  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

DRAWN = 1000  # tasks after the standard tunnel
GRIDS = {
    "practice": (judge.PRACTICE_CELLS, [(0.0, 0.0)]),
    "official": (judge.OFFICIAL_CELLS, list(judge.POSITIONS)),
}


def through_cargo(task: Task, n: int, offset: Offset) -> tuple[int, float]:
    """Links between two fluid cells that pass through a cargo circle on one grid, and how deep the deepest
    of them goes, in cells."""
    fluid = ~geometry.rasterise(task, None, n, offset)
    x, y = geometry.cell_centres(task, n, offset)
    count, deepest = 0, 0.0
    # One direction of each opposite pair, as in `geometry.wall_distances`: a link belongs to both of its cells.
    for d in (1, 2, 5, 6):
        rows, cols = np.nonzero(fluid & geometry.neighbour(fluid, d))
        px, py, dx, dy = x[cols], y[rows], CX[d] / n, CY[d] / n
        for cx, cy, diameter in task.cargos:
            ox, oy = px - cx, py - cy
            # The point of the link that is closest to the centre of the circle.
            t = np.clip(-(ox * dx + oy * dy) / (dx * dx + dy * dy), 0.0, 1.0)
            depth = 0.5 * diameter - np.hypot(ox + t * dx, oy + t * dy)
            count += int((depth > 0.0).sum())
            deepest = max(deepest, float(depth.max(initial=0.0)) * n)
    return count, deepest


def bound(diameter: float, n: int) -> float:
    """Depth in cells of the cap a diagonal link cuts off a circle when both of its ends lie on the circle."""
    return n * (0.5 * diameter - math.sqrt(0.25 * diameter**2 - 0.5 / n**2))


if __name__ == "__main__":
    tasks = exam_tasks(1 + DRAWN)
    smallest = min(diameter for task in tasks for _, _, diameter in task.cargos)
    report: dict = {"tasks": len(tasks), "smallest_cargo_diameter": smallest, "grids": {}}
    for name, (n, positions) in GRIDS.items():
        found = [[through_cargo(task, n, position) for position in positions] for task in tasks]
        depths = [max(depth for _, depth in grids) for grids in found]
        report["grids"][name] = {
            "cells_per_diameter": n,
            "positions": len(positions),
            "tasks_with_such_a_link": sum(any(count for count, _ in grids) for grids in found),
            "links": sum(count for grids in found for count, _ in grids),
            "links_on_the_standard_tunnel": sum(count for count, _ in found[0]),
            "deepest_in_cells": round(max(depths), 4),
            "task_of_the_deepest": int(np.argmax(depths)),
            "bound_in_cells_for_the_smallest_cargo": round(bound(smallest, n), 4),
            "bound_in_cells_for_the_first_cargo": round(bound(1.0, n), 4),
        }
    print(json.dumps(report, indent=1))
