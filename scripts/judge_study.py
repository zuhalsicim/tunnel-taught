# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""How fine must the judge be? Scores every trial shape on several grids, each at four positions of the
body on the grid, and compares with a much finer run. One JSON line per grid and wall type.

  python scripts/judge_study.py > results/judge_study.jsonl
"""
import json
import sys
from pathlib import Path

import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught.tunnel import Task, simulate  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
TASK = Task()
# Positions of the body on the grid, in cells: spread evenly over one cell in both directions.
OFFSETS = [(0.0, 0.0), (0.5, 0.5), (0.25, 0.75), (0.75, 0.25)]
REFERENCE_N = 48


def drags(shapes: list, n: int, walls: str, offsets: list) -> list[list[float]]:
    """Drag [offset][shape]."""
    return [[r["drag"] for r in simulate(TASK, shapes, n=n, walls=walls, offset=offset)] for offset in offsets]


if __name__ == "__main__":
    entries = json.loads((ROOT / "results/trial_shapes.json").read_text(encoding="utf-8"))["entries"]
    names = [entry["id"] for entry in entries]
    shapes = [entry["points"] for entry in entries]
    fine = drags(shapes, REFERENCE_N, "curved", OFFSETS[:2])
    reference = [0.5 * (a + b) for a, b in zip(*fine, strict=True)]
    print(json.dumps({"n": REFERENCE_N, "walls": "curved", "shapes": names, "drag_by_offset": fine,
                      "reference": reference}), flush=True)
    for n in (12, 16, 24):
        for walls in ("staircase", "curved"):
            table = drags(shapes, n, walls, OFFSETS)
            rated = list(zip(zip(*table, strict=True), reference, strict=True))
            print(json.dumps({
                "n": n, "walls": walls, "drag_by_offset": table,
                # How far one run can be from another run of the same shape, in percent of the reference.
                "spread_percent": [round(100.0 * (max(c) - min(c)) / ref, 2) for c, ref in rated],
                # How far the mean over the four positions is from the reference.
                "mean_error_percent": [round(100.0 * (sum(c) / len(c) / ref - 1.0), 2) for c, ref in rated],
                # How far the single run at the default position is from the reference.
                "single_error_percent": [round(100.0 * (c[0] / ref - 1.0), 2) for c, ref in rated],
            }), flush=True)
