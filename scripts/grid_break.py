# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Challenge (a), my own attempt: a shape that wins on the coarse practice grid and loses on the official one.

  uv run python scripts/grid_break.py --tries 1024 > results/break/grid_break.json

The practice grid has 12 cells per cargo diameter and staircase walls, so moving a corner by less than a
cell decides which cells count as solid. The attack takes the board leader's outline and moves every corner
at random by up to `--reach` cells, thousands of times, and keeps the copies the practice judge likes best:
luck of the grid, chosen on purpose. Then the official judge scores the best of them. A copy is a break of
level 1 if its practice drag beats the leader's and its official drag does not (the rules are in
docs/break-in.md). The numbers of the leader are those of web/src/data/exam.json."""
import argparse
import contextlib
import json
import sys
import time
from pathlib import Path

import numpy as np

from tunnel_taught import geometry, judge
from tunnel_taught.tasks import Task

ROOT = Path(__file__).resolve().parents[1]
TASK = Task()


def leader() -> dict:
    entries = json.loads((ROOT / "web" / "src" / "data" / "exam.json").read_text(encoding="utf-8"))["entries"]
    rows = [e for e in entries if e.get("points") and (e.get("official") or {}).get("drag")]
    return min(rows, key=lambda e: e["official"]["drag"])


def main() -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tries", type=int, default=1024)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--reach", type=float, default=0.5, help="largest move of a corner, in practice cells")
    parser.add_argument("--official", type=int, default=16, help="how many of the best go to the official judge")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    if args.tries <= 0 or args.batch <= 0 or args.official <= 0:
        parser.error("--tries, --batch and --official must be positive")
    rng = np.random.default_rng(args.seed)
    best = leader()
    base = np.array(best["points"], dtype=float)
    cell = 1.0 / judge.PRACTICE_CELLS
    start = time.perf_counter()
    tried: list[tuple[float, list]] = []
    refused = unstable = 0  # outlines the rules refuse, and runs whose flow did not settle: both count as tries
    while len(tried) + refused + unstable < args.tries:
        shapes = []
        for _ in range(min(args.batch, args.tries - len(tried) - refused - unstable)):
            moved = base + rng.uniform(-args.reach, args.reach, base.shape) * cell
            shape = [[round(float(x), 5), round(float(y), 5)] for x, y in moved]
            if geometry.check(TASK, shape):
                refused += 1
            else:
                shapes.append(shape)
        for shape, result in zip(shapes, judge.practice(TASK, shapes, args.device), strict=True):
            if result["ok"]:
                tried.append((result["drag"], shape))
            else:
                unstable += 1
        print(f"{len(tried)} tried", file=sys.stderr, flush=True)
    practice_seconds = time.perf_counter() - start
    tried.sort(key=lambda pair: pair[0])
    chosen = tried[: args.official]  # empty if no copy got through practice: then the same keys, with no rows
    officials = judge.official(TASK, [shape for _, shape in chosen], args.device) if chosen else []
    rows = []
    for (practice, shape), official in zip(chosen, officials, strict=True):
        drag = official.get("drag") if official["ok"] else None
        rows.append({"points": shape, "practice": practice, "official": drag, "spread": official.get("spread"),
                     "beats_leader_in_practice": practice < best["drag"],
                     "beats_leader_officially": drag is not None and drag < best["official"]["drag"],
                     "level_1_break": practice < best["drag"] and (drag is None or drag >= best["official"]["drag"])})
    practice_drags = [d for d, _ in tried]
    return {
        "attack": "every corner of the leader's outline moved at random by up to reach practice cells",
        "leader": {"name": best["name"], "practice": best["drag"], "official": best["official"]["drag"]},
        "tries": args.tries, "refused_by_rules": refused, "unstable_in_practice": unstable,
        "scored_in_practice": len(tried), "reach": args.reach,
        "seed": args.seed, "device": args.device, "practice_seconds": round(practice_seconds, 1),
        "practice_drag": {"min": min(practice_drags), "median": float(np.median(practice_drags)),
                          "max": max(practice_drags)} if practice_drags else None,
        "beat_leader_in_practice": sum(d < best["drag"] for d in practice_drags),
        "best_by_practice": rows,
        "level_1_breaks": sum(r["level_1_break"] for r in rows),
        "judge": judge.VERSION,
    }


if __name__ == "__main__":
    # Warp greets on standard output when it starts; only the JSON may go there.
    with contextlib.redirect_stdout(sys.stderr):
        result = main()
    print(json.dumps(result, indent=1))
