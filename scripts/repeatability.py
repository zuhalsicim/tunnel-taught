# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Does the same shape get the same drag again, and what does that depend on? One JSON line per question.

  python scripts/repeatability.py > results/repeatability.jsonl

sums     The six trial shapes, scored five times on this card with the force summed as fixed-point integers
         (the judge's rule), as float32 and as float64.
speed    The same three sums, timed in batches of 16.
cards    Two runs of the drag-floor study that are kept in the repository, one from an A100 and one from a
         T4: how many simulations of the same outline gave the same drag in every digit.
descent  The same two runs: how far the two gradient descents from the bare cargo are apart, step by step.
"""
import importlib.util
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from types import ModuleType

import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import tunnel  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
TASK = tunnel.Task()
FLOOR = ROOT / "results/drag_floor"


def source_with(kind: str) -> str:
    """The solver's source with the force summed as `kind`. Nothing else changes."""
    source = Path(tunnel.__file__).read_text(encoding="utf-8")
    for old, new in (
        ("force: wp.array3d[wp.int64]", f"force: wp.array3d[wp.{kind}]"),
        ("wp.int64(wp.float64(fx) * FORCE_SCALE)", f"wp.{kind}(fx)"),
        ("wp.int64(wp.float64(fy) * FORCE_SCALE)", f"wp.{kind}(fy)"),
        ("(block, batch, 2), dtype=wp.int64", f"(block, batch, 2), dtype=wp.{kind}"),
        ("(2.0 / (u * u * n) / 2.0**FORCE_BITS)", "(2.0 / (u * u * n))"),
    ):
        if source.count(old) != 1:
            raise ValueError(f"tunnel.py no longer holds this text exactly once: {old}")
        source = source.replace(old, new)
    return source


def solver_with(kind: str, folder: Path) -> ModuleType:
    # Warp reads a kernel's source from its file, so the changed solver has to be one.
    path = folder / f"tunnel_{kind}.py"
    path.write_text(source_with(kind), encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"tunnel_taught.tunnel_{kind}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def sums(solvers: dict[str, ModuleType], shapes: list) -> dict:
    def drags(solver: ModuleType, batch: list) -> list[float]:
        return [run["drag"] for run in solver.simulate(TASK, batch)]

    out = {}
    for name, solver in solvers.items():
        # Three times in one batch, once in a larger one, once alone.
        runs = [drags(solver, shapes) for _ in range(3)]
        runs.append(drags(solver, (shapes * 3)[:16])[: len(shapes)])
        runs.append([drags(solver, [shape])[0] for shape in shapes])
        per_shape = list(zip(*runs, strict=True))
        out[name] = {"drag_by_run": runs, "different_values_per_shape": [len(set(values)) for values in per_shape],
                     "largest_gap": max(max(values) - min(values) for values in per_shape)}
    return out


def speed(solvers: dict[str, ModuleType], shapes: list) -> dict:
    nx, ny = round(TASK.length * 12), round(TASK.height * 12)
    updates = 16 * nx * ny * int(TASK.flow_throughs * nx / TASK.wind_speed)
    seconds = {name: [] for name in solvers}
    # In turns, so that a card that gets warmer slows all three alike.
    for _ in range(5):
        for name, solver in solvers.items():
            start = time.perf_counter()
            solver.simulate(TASK, (shapes * 3)[:16])
            seconds[name].append(time.perf_counter() - start)
    return {name: {"seconds": [round(s, 3) for s in taken],
                   "million_cell_updates_per_second": round(updates / statistics.median(taken) / 1e6)}
            for name, taken in seconds.items()}


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def cards() -> dict:
    outlines, simulations, equal = set(), 0, 0
    for a100, t4 in zip(lines(FLOOR / "score.jsonl"), lines(FLOOR / "colab/score.jsonl"), strict=True):
        outline = json.dumps(a100["points"])
        if a100["points"] != t4["points"] or outline in outlines:
            continue
        outlines.add(outline)
        for judge in ("official", "reference_48"):
            pairs = list(zip(a100[judge]["drag_by_position"], t4[judge]["drag_by_position"], strict=True))
            simulations += len(pairs)
            equal += sum(a == b for a, b in pairs)
    return {"same_outlines": len(outlines), "simulations": simulations, "same_in_every_digit": equal}


def descent() -> dict:
    pairs = zip(lines(FLOOR / "descent_bare.jsonl"), lines(FLOOR / "colab/descent_bare.jsonl"), strict=True)
    return {"drag_gap_by_step": [abs(a100["drag"] - t4["drag"]) for a100, t4 in pairs]}


if __name__ == "__main__":
    entries = json.loads((ROOT / "results/trial_shapes.json").read_text(encoding="utf-8"))["entries"]
    outlines = [entry["points"] for entry in entries]
    with tempfile.TemporaryDirectory() as folder:
        by_sum = {"integer": tunnel} | {kind: solver_with(kind, Path(folder)) for kind in ("float32", "float64")}
        where = {"card": wp.get_device().name, "warp": wp.__version__, "n": 12, "walls": "curved"}
        print(json.dumps({"check": "sums", **where, "shapes": [entry["id"] for entry in entries],
                          **sums(by_sum, outlines)}), flush=True)
        print(json.dumps({"check": "speed", **where, "batch": 16, **speed(by_sum, outlines)}), flush=True)
    print(json.dumps({"check": "cards", "cards": ["A100-40GB", "Tesla T4"], **cards()}), flush=True)
    print(json.dumps({"check": "descent", "cards": ["A100-40GB", "Tesla T4"], **descent()}), flush=True)
