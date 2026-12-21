# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The long checks of the referee. Each check prints one JSON line.

Run all of them, or name the ones you want:  python scripts/validate_referee.py a b c d
  a  staircase walls reproduce the numbers of the double-precision reference solver
  b  grid convergence, curved against staircase walls
  c  smoothness of the score when the shape changes a little
  d  speed
  e  the published benchmark: a cylinder in a channel (Schaefer and Turek 1996)
  f  the recorded official scores of the first trial, run again on the card at hand
  bands  classify the recorded cylinder file; does not rerun the solver and does not run a 3D case
"""
import json
import math
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import warp as wp

# The script runs from a checkout without installing the package.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import judge  # noqa: E402
from tunnel_taught.tunnel import Task, coefficients, simulate  # noqa: E402

wp.config.log_level = wp.LOG_WARNING  # keeps the output to the JSON lines
TASK = Task()
GPU = "cuda:0" if wp.is_cuda_available() else None
# Drag at 12 cells per diameter from the reference solver (numba, double precision, staircase walls). That
# solver has no damping stretch before its outlet, so the check against it runs without one. It also knows
# solid cells only: the tips of the nose and the tail, which are thinner than a cell, are walls here and air
# there. That is the 0.06 % by which the second shape differs.
REFERENCE = {"cargo": 1.558, "nose_tail": 1.1584}
PLAIN = replace(TASK, damping_length=0.0)


def nose_tail(nose: float, tail: float, k: int = 20) -> list[list[float]]:
    """The cargo circle with a pointed nose and a pointed tail: tangents from two points on the axis."""
    r = 0.5
    at_tail, at_nose = math.acos(r / tail), math.acos(r / nose)
    arc = [(math.pi - at_nose - at_tail) * a / (k - 1) for a in range(k)]
    upper = [[r * math.cos(at_tail + t), r * math.sin(at_tail + t)] for t in arc]
    lower = [[r * math.cos(math.pi + at_nose + t), r * math.sin(math.pi + at_nose + t)] for t in arc]
    return [[round(x, 4), round(y, 4)] for x, y in [[tail, 0.0], *upper, [-nose, 0.0], *lower]]


SHAPES = {"cargo": None, "nose_tail": nose_tail(1.2, 4.0)}


def drags(shapes: list, n: int, walls: str, task: Task = TASK) -> list[float]:
    return [round(result["drag"], 4) for result in simulate(task, shapes, n=n, walls=walls, device=GPU)]


def check_a() -> dict:
    found = dict(zip(SHAPES, drags(list(SHAPES.values()), 12, "staircase", PLAIN), strict=True))
    worst = max(abs(found[name] / REFERENCE[name] - 1.0) for name in SHAPES)
    return {"check": "a staircase against reference", "n": 12, "drag": found, "reference": REFERENCE,
            "worst_deviation_percent": round(100.0 * worst, 3), "within_0.3_percent": worst < 0.003}


def check_b() -> dict:
    grids = [12, 16, 24]
    out = {"check": "b grid convergence", "n": grids}
    for walls in ("staircase", "curved"):
        table = [drags(list(SHAPES.values()), n, walls) for n in grids]
        for column, name in enumerate(SHAPES):
            series = [row[column] for row in table]
            out[f"{name} {walls}"] = series
            out[f"{name} {walls} spread_percent"] = round(100.0 * (max(series) - min(series)) / series[-1], 2)
    return out


def check_c() -> dict:
    tails = [round(4.0 + 0.02 * k, 2) for k in range(11)]
    out = {"check": "c smoothness", "n": 12, "nose": 1.2, "tail": tails}
    for walls in ("staircase", "curved"):
        series = drags([nose_tail(1.2, t) for t in tails], 12, walls)
        # A smooth curve has small second differences; a jump shows up as a large one.
        bends = [abs(a - 2.0 * b + c) for a, b, c in zip(series, series[1:], series[2:], strict=False)]
        out[walls] = series
        out[f"{walls} largest_second_difference"] = round(max(bends), 4)
    return out


def check_d() -> dict:
    nx, ny = round(TASK.length * 12), round(TASK.height * 12)
    cells_per_run = nx * ny * int(TASK.flow_throughs * nx / TASK.wind_speed)
    out = {"check": "d speed", "n": 12, "walls": "curved", "cell_updates_per_run": cells_per_run}
    for device, batches in ((GPU, [1, 16, 64]), ("cpu", [1])):
        if device is None:
            continue
        name = wp.get_device(device).name
        simulate(Task(flow_throughs=0.01), [None], device=device)  # compile and load the kernel before timing
        for batch in batches:
            shapes = [nose_tail(1.2, 4.0 + 0.02 * (k % 11)) for k in range(batch)]
            start = time.perf_counter()
            simulate(TASK, shapes, device=device)
            seconds = time.perf_counter() - start
            out[f"{name}, batch {batch}"] = {
                "seconds": round(seconds, 2),
                "million_cell_updates_per_second": round(batch * cells_per_run / seconds / 1e6),
                "simulations_per_minute": round(60.0 * batch / seconds, 1),
            }
    return out


# The benchmark channel in cylinder diameters: 22 long and 4.1 high, the cylinder 2 from the inlet and
# 0.05 below the middle. The Reynolds number is built on the mean wind of the parabolic inlet.
CHANNEL = {"length": 22.0, "height": 4.1, "inlet_distance": 2.0, "cargos": ((0.0, -0.05, 1.0),), "channel": True}
# Accepted ranges from the benchmark paper.
STEADY = {"drag": (5.57, 5.59), "lift": (0.0104, 0.0110)}
SHEDDING = {"drag_max": (3.22, 3.24), "lift_max": (0.99, 1.01), "strouhal": (0.295, 0.305)}
# Cells per diameter, wall rule, mean wind. The lattice error grows with the square of the wind speed,
# so the slower runs show how much of the remaining gap is compressibility.
STEADY_RUNS = [(20, "staircase", 0.04), (20, "curved", 0.04), (40, "staircase", 0.04), (40, "curved", 0.04),
               (40, "curved", 0.02), (40, "curved", 0.01)]
SHEDDING_RUNS = [(20, "staircase", 0.04), (20, "curved", 0.04), (40, "curved", 0.04), (40, "curved", 0.02)]


def check_e() -> dict:
    out = {"check": "e benchmark channel", "steady_reference": STEADY, "shedding_reference": SHEDDING}
    for n, walls, wind in STEADY_RUNS:
        task = Task(reynolds=20.0, flow_throughs=6.0, wind_speed=wind, **CHANNEL)
        steady = simulate(task, [None], n=n, walls=walls, device=GPU)[0]
        out[f"Re 20, n {n}, {walls}, wind {wind}"] = {
            "drag": round(steady["drag"], 4), "lift": round(steady["lift_mean"], 4)}
    for n, walls, wind in SHEDDING_RUNS:
        task = Task(reynolds=100.0, flow_throughs=12.0, wind_speed=wind, **CHANNEL)
        cd, cl, _ = coefficients(task, [None], n=n, walls=walls, device=GPU)
        cd, cl = cd[len(cd) // 2:, 0], cl[len(cl) // 2:, 0]
        # One shedding period lies between two upward crossings of the mean lift.
        upward = np.nonzero((cl[:-1] < cl.mean()) & (cl[1:] >= cl.mean()))[0]
        period = float(np.diff(upward).mean())
        out[f"Re 100, n {n}, {walls}, wind {wind}"] = {
            "drag_max": round(float(cd.max()), 4), "lift_max": round(float(cl.max()), 4),
            "strouhal": round(n / (wind * period), 4)}
    return out


def check_f() -> dict:
    recorded = json.loads((ROOT / "results/trial_official.json").read_text(encoding="utf-8"))["entries"]
    entries = json.loads((ROOT / "results/trial_shapes.json").read_text(encoding="utf-8"))["entries"]
    scores = judge.official(TASK, [entry["points"] for entry in entries], device=GPU)
    worst = 0.0
    for entry, score in zip(entries, scores, strict=True):
        was = recorded[entry["id"]]
        pairs = zip([score["drag"], score["spread"], *score["drag_by_position"]],
                    [was["drag"], was["spread"], *was["drag_by_position"]], strict=True)
        worst = max(worst, *(abs(round(found, 4) - old) for found, old in pairs))
    return {"check": "f recorded scores on this card", "card": wp.get_device(GPU).name,
            "numbers": (2 + len(judge.POSITIONS)) * len(entries), "largest_difference": round(worst, 4)}


def recorded_bands() -> dict:
    """The five headline figures of the committed benchmark file, against that file's bands."""
    from tunnel_taught.benchmark import classify_benchmark

    record = json.loads((ROOT / "results" / "benchmark_channel.jsonl").read_text(encoding="utf-8").splitlines()[0])
    return classify_benchmark(record)


if __name__ == "__main__":
    if sys.argv[1:] == ["bands"]:
        print(json.dumps(recorded_bands()), flush=True)
        raise SystemExit(0)
    checks = {"a": check_a, "b": check_b, "c": check_c, "d": check_d, "e": check_e, "f": check_f}
    for key in sys.argv[1:] or checks:
        print(json.dumps(checks[key]()), flush=True)
