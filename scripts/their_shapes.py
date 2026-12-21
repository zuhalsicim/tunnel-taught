# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Bodies from other people's work, in this tunnel at the exam's settings (entry 49 of DECISIONS.md).

Each body comes from a public source, named in SHAPES. None of them is a task of the exam: they have no
cargo, and they are scored with the exam's tunnel and the official judge, plus the mean lift.

In results/their_shapes, with RUN for "uv run --group study python ../../scripts/their_shapes.py":

  RUN score > scores.json                       the bodies, official judge, the lift kept as well
  RUN score tower-0deg > tower-48.json           the square tower again on a finer grid
  RUN score tower-22.5deg tower-45deg > tower-48-angles.json
  RUN search ahmed-fairing > ahmed-fairing.jsonl         CMA-ES on the practice judge
  RUN rescore ahmed-fairing < ahmed-fairing.jsonl > ahmed-fairing.json
  RUN search naca-lift-to-drag > naca-lift-to-drag.jsonl
  RUN rescore naca-lift-to-drag < naca-lift-to-drag.jsonl > naca-lift-to-drag.json
  RUN figures .                                  one picture of the flow per body

Lengths are in the tunnel's unit, the diameter of the exam's cargo; the Reynolds number is built on it.
"""
import json
import math
import sys
from pathlib import Path

import cma
import numpy as np
import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import geometry, judge, shapes, tunnel  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
EXAM = Task()  # the exam's tunnel: Reynolds number 100, the cylinder of diameter 1 as cargo
OPEN = Task(cargos=())  # the same tunnel with nothing in it but the body that is scored


def rotate(points: np.ndarray, degrees: float) -> np.ndarray:
    """Turn a body nose up by the given angle of attack about the origin; the wind blows along +x."""
    a = math.radians(degrees)
    x, y = points[:, 0], points[:, 1]
    return np.stack([x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)], axis=1)


def polygon(points: np.ndarray) -> list[list[float]]:
    return [[round(float(x), 5), round(float(y), 5)] for x, y in points]


def naca4(code: str, chord: float, alpha: float, vertices: int = 64) -> list[list[float]]:
    """NACA four-digit aerofoil (Jacobs, Ward and Pinkerton 1933), with the closed trailing edge
    (last coefficient -0.1036). The quarter chord sits at the origin, the angle of attack turns it nose up."""
    m, p, t = int(code[0]) / 100, int(code[1]) / 10, int(code[2:]) / 100
    top = vertices // 2 + 1
    x = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, top)))  # leading edge to trailing edge, dense at both
    thickness = 5 * t * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1036 * x**4)
    if m > 0:
        front = x < p
        camber = np.where(front, m / p**2 * (2 * p * x - x**2), m / (1 - p) ** 2 * (1 - 2 * p + 2 * p * x - x**2))
        slope = np.where(front, 2 * m / p**2 * (p - x), 2 * m / (1 - p) ** 2 * (p - x))
    else:
        camber, slope = np.zeros_like(x), np.zeros_like(x)
    theta = np.arctan(slope)
    upper = np.stack([x - thickness * np.sin(theta), camber + thickness * np.cos(theta)], axis=1)
    lower = np.stack([x + thickness * np.sin(theta), camber - thickness * np.cos(theta)], axis=1)
    # Upper side from the trailing edge to the nose, then the lower side back, without its two ends.
    outline = np.concatenate([upper[::-1], lower[1:-1]]) - [0.25, 0.0]
    return polygon(rotate(outline * chord, alpha))


def ahmed(slant: float = 25.0, length: float = 3.0, arc: int = 8) -> list[list[float]]:
    """Centre-line section of the Ahmed body (Ahmed, Ramm and Faltin 1984, SAE 840300): 1044 mm long,
    288 mm high, front edges rounded with 100 mm, a slanted rear face 222 mm long at the given angle and a
    square base below it. Scaled to `length`, nose at x = -length / 3, centred on y = 0. No ground, no stilts."""
    s = length / 1044.0
    half, radius = 144.0, 100.0
    drop, run = 222.0 * math.sin(math.radians(slant)), 222.0 * math.cos(math.radians(slant))
    corners = [(1044.0, -half), (1044.0, half - drop), (1044.0 - run, half)]
    angles = np.linspace(0.5 * math.pi, math.pi, arc + 1)  # top front edge, from the roof to the nose
    corners += [(radius + radius * math.cos(a), half - radius + radius * math.sin(a)) for a in angles]
    angles = np.linspace(math.pi, 1.5 * math.pi, arc + 1)  # bottom front edge, from the nose to the floor
    corners += [(radius + radius * math.cos(a), -half + radius + radius * math.sin(a)) for a in angles]
    # Between the two arcs the front face is flat, 88 mm high.
    return polygon(np.array(corners) * s - [length / 3.0, 0.0])


def tower(side: float = 1.0, wind: float = 0.0, radius: float = 0.0, arc: int = 6) -> list[list[float]]:
    """Square floor plan of a tower, side `side`, with the wind turned by `wind` degrees against its face.
    A positive `radius` rounds the four vertical edges."""
    h = 0.5 * side
    if radius <= 0.0:
        points = np.array([(h, -h), (h, h), (-h, h), (-h, -h)])
    else:
        points = []
        for cx, cy, start in ((h - radius, -h + radius, -0.5), (h - radius, h - radius, 0.0),
                              (-h + radius, h - radius, 0.5), (-h + radius, -h + radius, 1.0)):
            for a in np.linspace(start * math.pi, (start + 0.5) * math.pi, arc + 1):
                points.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
        points = np.array(points)
    return polygon(rotate(points, wind))


# name: (task, outline, where the body comes from). None as the outline is the exam's cargo, the cylinder.
SHAPES = {
    "cylinder": (EXAM, None, "Schaefer and Turek 1996, the body of the referee's benchmark (entry 3)"),
    "ahmed-25": (OPEN, ahmed(25.0), "Ahmed, Ramm and Faltin 1984 (SAE 840300), 25 degree slant, centre line"),
    "naca-2412-4deg": (OPEN, naca4("2412", 3.0, 4.0), "NACA 2412 at 4 degrees, a member of the NACA "
                                                    "four-digit family that AirfRANS (Bonnet et al. 2022) draws"),
    "naca-0012-4deg": (OPEN, naca4("0012", 3.0, 4.0), "NACA 0012 at 4 degrees, the start of the search "
                                                    "for lift over drag (after Baque et al. 2018)"),
    "tower-0deg": (OPEN, tower(1.0, 0.0), "square plan of a tower, wind on a face (AIJ Case D: 0 degrees)"),
    "tower-22.5deg": (OPEN, tower(1.0, 22.5), "the same plan, wind at 22.5 degrees (AIJ Case D)"),
    "tower-45deg": (OPEN, tower(1.0, 45.0), "the same plan, wind on the corner (AIJ Case D: 45 degrees)"),
    "tower-rounded-0deg": (OPEN, tower(1.0, 0.0, 0.15), "the same plan, edges rounded with 0.15 of the side"),
}
# The aerofoil is also measured on a coarser and a finer grid than the official one.
GRIDS = {"naca-2412-4deg": (12, 24, 48), "tower-0deg": (24, 48), "tower-22.5deg": (24, 48), "tower-45deg": (24, 48)}


def official(task: Task, outlines: list, cells: int = judge.OFFICIAL_CELLS) -> list[dict]:
    """The official judge (judge.official), keeping the lift as well: the same positions, grid and walls,
    and no score where the positions disagree by more than judge.AGREEMENT."""
    runs = [tunnel.simulate(task, outlines, cells, judge.OFFICIAL_WALLS, None, p) for p in judge.POSITIONS]
    out = []
    for per_position in zip(*runs, strict=True):
        if not all(run["ok"] for run in per_position):
            out.append({"ok": False, "error": next(run for run in per_position if not run["ok"])["error"]})
            continue
        drags = [run["drag"] for run in per_position]
        lifts = [run["lift_mean"] for run in per_position]
        mean, spread = sum(drags) / len(drags), max(drags) - min(drags)
        row = {"ok": spread <= judge.AGREEMENT * mean, "drag": mean, "spread": spread,
               "lift": sum(lifts) / len(lifts), "drag_by_position": drags, "lift_by_position": lifts,
               "lift_swing": max(run["lift_swing"] for run in per_position),
               "area": per_position[0]["area"], "length": per_position[0]["length"], "cells": cells}
        out.append(row)
    return out


def score(names: list[str]) -> None:
    """All shapes on the official grid, and the shapes of GRIDS on their other grids too. Names given:
    only those shapes, on their other grids only."""
    rows = {}
    for name, (task, outline, source) in SHAPES.items():
        if names and name not in names:
            continue
        for cells in GRIDS.get(name, (judge.OFFICIAL_CELLS,)):
            if names and cells == judge.OFFICIAL_CELLS:
                continue
            key = name if cells == judge.OFFICIAL_CELLS else f"{name}@{cells}"
            rows[key] = {"source": source, "outline": outline, **official(task, [outline], cells)[0]}
            # A run that failed has only `ok` and `error`; it is kept in the results like any other.
            shown = {k: rows[key][k] for k in ("drag", "lift", "spread", "error") if k in rows[key]}
            print(key, json.dumps(shown), file=sys.stderr)
    print(json.dumps({"judge": judge.VERSION, "reynolds": EXAM.reynolds, "wind_speed": EXAM.wind_speed,
                      "flow_throughs": EXAM.flow_throughs, "shapes": rows}, indent=1))


# Two searches with CMA-ES on the practice judge, the way the long search of entry 10 ran.
PENALTY = 10.0
POPULATION, GENERATIONS = 16, 30
AHMED = np.array(SHAPES["ahmed-25"][1])
NACA_AREA = geometry.body_area(OPEN, SHAPES["naca-0012-4deg"][1])


def boundary(points: np.ndarray, step: float = 0.01) -> np.ndarray:
    """Points every `step` along a closed outline, its corners included."""
    out = []
    for a, b in zip(points, np.roll(points, -1, axis=0), strict=True):
        k = max(1, math.ceil(np.hypot(*(b - a)) / step))
        out += [a + (b - a) * i / k for i in range(k)]
    return np.array(out)


AHMED_EDGE = boundary(AHMED)


def ahmed_fairing(p: np.ndarray) -> list[list[float]]:
    """A smooth body that has to hold the whole Ahmed body: a fairing put over it. Free: where its nose and
    tail are, how round they close, and its upper and lower sides."""
    return shapes.outline(p, OPEN.y_max)


def ahmed_fairing_misses(outline) -> float:
    """Share of the Ahmed body's outline that the fairing leaves outside."""
    return float(1.0 - geometry.inside(OPEN, outline, AHMED_EDGE[:, 0], AHMED_EDGE[:, 1]).mean())


def naca_lift_to_drag(p: np.ndarray) -> list[list[float]]:
    """An aerofoil of the same chord and angle as the start: round nose, sharp tail, both sides free."""
    q = np.concatenate([[-0.75, 2.25, 0.5, 1.0], p])
    return polygon(rotate(np.array(shapes.outline(q, OPEN.y_max)), 4.0))


SEARCHES = {
    # Fitness: drag. Bounds: nose and tail of the fairing, exponents, the two sides.
    "ahmed-fairing": {
        "low": [-1.6, 2.0, 0.3, 0.3] + [0.0] * 8, "high": [-1.0, 3.5, 1.2, 1.5] + [1.0] * 8,
        "start": [-1.1, 2.3, 0.5, 0.6] + [0.6] * 8, "make": ahmed_fairing,
    },
    # Fitness: minus lift over drag, as in Baque et al. 2018. Rule: at least the area of the NACA 0012.
    "naca-lift-to-drag": {
        "low": [0.0] * 8, "high": [0.6] * 8, "start": [0.17] * 8, "make": naca_lift_to_drag,
    },
}


def fitness(name: str, outlines: list, results: list[dict]) -> list[float]:
    values = []
    for outline, r in zip(outlines, results, strict=True):
        if not r["ok"]:
            values.append(PENALTY)
        elif name == "ahmed-fairing":
            miss = ahmed_fairing_misses(outline)
            values.append(r["drag"] if miss == 0.0 else PENALTY + miss)
        else:
            short = max(0.0, NACA_AREA - r["area"]) / NACA_AREA
            values.append(-r["lift_mean"] / r["drag"] if short == 0.0 else PENALTY + short)
    return values


def search(name: str) -> None:
    s = SEARCHES[name]
    low, high = np.array(s["low"]), np.array(s["high"])
    options = {"bounds": [low.tolist(), high.tolist()], "CMA_stds": (high - low).tolist(),
               "popsize": POPULATION, "seed": 1, "verbose": -9}
    strategy = cma.CMAEvolutionStrategy(s["start"], 0.2, options)
    for generation in range(GENERATIONS):
        candidates = [c.tolist() for c in strategy.ask()]
        outlines = [s["make"](np.array(c)) for c in candidates]
        results = judge.practice(OPEN, outlines)
        values = fitness(name, outlines, results)
        strategy.tell(candidates, values)
        print(json.dumps({"generation": generation, "params": candidates, "fitness": values,
                          "drag": [r.get("drag") for r in results],
                          "lift": [r.get("lift_mean") for r in results]}), flush=True)


def rescore(name: str) -> None:
    """The best try of the search and the shape it started from, measured by the official judge."""
    tries = []
    for line in sys.stdin:
        g = json.loads(line)
        tries += zip(g["fitness"], g["params"], strict=True)
    value, params = min(tries)
    make = SEARCHES[name]["make"]
    start = "ahmed-25" if name == "ahmed-fairing" else "naca-0012-4deg"
    best = make(np.array(params))
    measured = official(OPEN, [SHAPES[start][1], best])
    print(json.dumps({"search": name, "tries": len(tries), "practice_fitness": value, "params": params,
                      "start": {"name": start, **measured[0]},
                      "best": {"outline": best, **measured[1]}}, indent=1))


def flow(task: Task, outline, cells: int = judge.OFFICIAL_CELLS) -> np.ndarray:
    """Vorticity [row, column] at the end of one official-grid run, in units of wind speed over length."""
    kind, q = tunnel.lattice(task, outline, cells, judge.OFFICIAL_WALLS, (0.0, 0.0))
    kind, q = kind[None], q[None]
    ny, nx = kind.shape[1:]
    u = task.wind_speed
    even, odd = tunnel.relaxation_rates(task, cells)
    side = 0.01 * u * np.sin(4.0 * math.pi * (np.arange(nx) + 0.5) / nx)
    cu = 3.0 * (geometry.CX[:, None, None] * u + geometry.CY[:, None, None] * side)
    f0 = np.array(tunnel.WEIGHTS)[:, None, None] * (cu + 0.5 * cu * cu - 1.5 * (u * u + side * side))
    f0 = np.broadcast_to(f0, (9, ny, nx))
    steps = int(task.flow_throughs * nx / u)
    src = wp.array(np.ascontiguousarray(f0[None]), dtype=tunnel.Real)
    dst = wp.zeros_like(src)
    args = [wp.array(kind, dtype=wp.uint8), wp.array(q, dtype=tunnel.Real), wp.array(np.full(ny, u), dtype=tunnel.Real),
            wp.array(even, dtype=tunnel.Real), wp.array(odd, dtype=tunnel.Real)]
    force, unstable = wp.zeros((1, 1, 2), dtype=wp.int64), wp.zeros(1, dtype=wp.int32)
    for _ in range(steps):
        wp.launch(tunnel.step, dim=kind.shape, inputs=[src, *args, 0, -1], outputs=[dst, force, unstable])
        src, dst = dst, src
    h = src.numpy()[0]
    rho = 1.0 + h.sum(axis=0)
    ux = np.tensordot(geometry.CX, h, axes=1) / rho
    uy = np.tensordot(geometry.CY, h, axes=1) / rho
    vort = (np.gradient(uy, axis=1) - np.gradient(ux, axis=0)) * cells / u
    vort[kind[0] == tunnel.SOLID] = np.nan
    return vort


def figures(folder: str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder = Path(folder)
    scores = json.loads((folder / "scores.json").read_text())["shapes"]
    extra = {}
    for name in SEARCHES:
        path = folder / f"{name}.json"
        if path.exists():
            extra[name] = json.loads(path.read_text())
    # The taught designer's exam shapes around the cylinder: the fifth best of its ten is drawn, the lower median.
    lines = (ROOT / "results/exam/lfm3-1.7b-grpo.jsonl").read_text().splitlines()
    exam = sorted(map(json.loads, lines), key=lambda r: r["drag"] if r["ok"] else math.inf)
    taught = {"outline": exam[4]["points"], "drag": exam[4]["drag"], "lift": None}
    plots = {"cylinder": ["cylinder", "taught-designer"], "ahmed-25": ["ahmed-25", "ahmed-fairing"],
             "naca-2412-4deg": ["naca-2412-4deg"], "naca-0012-4deg": ["naca-0012-4deg", "naca-lift-to-drag"],
             "tower": ["tower-0deg", "tower-45deg"]}
    for figure, names in plots.items():
        fig, axes = plt.subplots(len(names), 1, figsize=(9, 2.9 * len(names)), squeeze=False)
        for ax, name in zip(axes[:, 0], names, strict=True):
            if name == "taught-designer":
                task, outline, row = EXAM, taught["outline"], taught
            elif name in SEARCHES:
                task, outline, row = OPEN, extra[name]["best"]["outline"], extra[name]["best"]
            else:
                task, outline, _ = SHAPES[name]
                row = scores[name]
            vort = flow(task, outline)
            x, y = geometry.cell_centres(task, judge.OFFICIAL_CELLS)
            ax.imshow(vort, origin="lower", cmap="RdBu_r", vmin=-3, vmax=3,
                      extent=(x[0], x[-1], y[0], y[-1]), interpolation="bilinear")
            if outline is not None:
                ax.fill(*np.array(outline + outline[:1]).T, color="0.25")
            for cx, cy, d in task.cargos:
                ax.add_patch(plt.Circle((cx, cy), d / 2, color="0.25"))
            ax.set_xlim(-2.5, 9.0)
            ax.set_ylim(-2.0, 2.0)
            ax.set_aspect("equal")
            ax.set_xticks([])
            ax.set_yticks([])
            if "drag" not in row:  # a failed run has no numbers to show, only its error
                ax.set_title(f"{name}: no score ({row['error']})", fontsize=9, loc="left")
                continue
            lift = "" if row["lift"] is None else f", lift {row['lift']:.4f}"
            scored = "official judge" if row.get("ok", True) else "no official score: grid positions disagree"
            ax.set_title(f"{name}: drag {row['drag']:.4f}{lift} ({scored}, Re 100 on unit length)",
                         fontsize=9, loc="left")
        fig.tight_layout()
        fig.savefig(folder / f"{figure}.png", dpi=110)
        plt.close(fig)
        print(figure, file=sys.stderr)


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "score":
        score(sys.argv[2:])
    elif command == "search":
        search(sys.argv[2])
    elif command == "rescore":
        rescore(sys.argv[2])
    elif command == "figures":
        figures(sys.argv[2])
