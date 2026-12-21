# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""How low can drag go on the exam's task? Gradient descent on a free outline, with the gradient of the drag
taken through the lattice Boltzmann tunnel by automatic differentiation (NVIDIA Warp).

  python scripts/drag_floor.py check                       # the gradient against finite differences
  python scripts/drag_floor.py memory                      # how far back the gradient must look
  python scripts/drag_floor.py descend best > run.jsonl    # descent from the best known outline
  python scripts/drag_floor.py descend bare > run.jsonl    # descent from the bare cargo
  python scripts/drag_floor.py score run.jsonl ...         # official judge and 48 cells for the end points
  python scripts/drag_floor.py heights run.jsonl ...       # the same outlines in taller tunnels
  python scripts/drag_floor.py summary results/drag_floor  # every figure the README quotes, from a run

The differentiable tunnel kernel and outline parameterisation live in scripts/drag_floor_adjoint.py;
post-run scoring and summary aggregation live in scripts/drag_floor_reporting.py.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import warp as wp

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
for extra in (str(SCRIPTS_DIR), str(ROOT / "src")):
    if extra not in sys.path:
        sys.path.insert(0, extra)

from drag_floor_adjoint import (  # noqa: E402
    INSIDE,
    STARTS,
    TASK,
    Real,
    Tunnel,
    best_known,
    bump_weights,
    chain_rule,
    crossing_derivatives,
    fit,
    outline,
    project,
    rounded,
    smooth,
)
from drag_floor_reporting import heights, score, summary  # noqa: E402

from tunnel_taught import geometry, judge  # noqa: E402


def settings(argv: list[str]) -> dict:
    """key=value pairs from the command line over the defaults of a descent at the official grid."""
    out = {
        "cells": judge.OFFICIAL_CELLS,
        "steps": 60,
        "spin_up": 4.0,
        "settle": 4000,
        "memory": 3000,
        "window": 8000,
        "segment": 100,
        "step": 0.02,
        "end_step": 0.004,
        "smooth": 2.0,
        "momentum": 0.7,
        "hours": 0.0,
    }
    for item in argv:
        key, value = item.split("=")
        out[key] = type(out[key])(value)
    return out


def descend(start: str, argv: list[str]) -> None:
    """Gradient descent on the outline at the official grid and its four positions."""
    s = settings(argv)
    n = s["cells"]
    theta = fit(STARTS[start]())
    flow = Tunnel(TASK, n, judge.POSITIONS)
    flow.set_outline(outline(theta))
    clock = time.time()
    flow.run(int(s["spin_up"] * round(TASK.length * n) / TASK.wind_speed))
    velocity = np.zeros_like(theta)
    for k in range(s["steps"] + 1):
        flow.set_outline(outline(theta))
        flow.run(s["settle"])
        mean, g_wall, by_position = flow.gradient(s["memory"], s["window"], s["segment"])
        if not math.isfinite(mean):
            raise SystemExit(f"step {k}: the flow blew up")
        vertex = sum(
            crossing_derivatives(TASK, outline(theta), n, offset, flow.q[b], g_wall[b])
            for b, offset in enumerate(flow.positions)
        )
        g = chain_rule(vertex)
        print(
            json.dumps(
                {
                    "start": start,
                    "step": k,
                    "drag": mean,
                    "drag_by_position": by_position.tolist(),
                    "gradient": g.tolist(),
                    "theta": theta.tolist(),
                    "points": rounded(theta),
                    "seconds": round(time.time() - clock, 1),
                    "settings": s,
                }
            ),
            flush=True,
        )
        if k == s["steps"] or (s["hours"] and time.time() - clock > 3600.0 * s["hours"]):
            break
        size = s["step"] * (s["end_step"] / s["step"]) ** (k / max(s["steps"] - 1, 1))
        sides = np.concatenate([smooth(g[2 : 2 + INSIDE], s["smooth"]), smooth(g[2 + INSIDE :], s["smooth"])])
        direction = np.concatenate(
            [g[:2] / np.maximum(np.abs(g[:2]), 1e-12), sides / max(np.abs(sides).max(), 1e-12)]
        )
        velocity = s["momentum"] * velocity + (1.0 - s["momentum"]) * direction
        theta = project(theta - size * velocity / max(np.abs(velocity).max(), 1e-12))
        if geometry.check(TASK, rounded(theta)) is not None:
            raise SystemExit(f"step {k}: {geometry.check(TASK, rounded(theta))}")


def check(argv: list[str]) -> None:
    """The gradient of the tunnel against finite differences, in double precision on a coarse grid."""
    s = {"cells": 8, "develop": 8000, "memory": 200, "window": 400, "segment": 100, "h": 1e-5}
    for item in argv:
        key, value = item.split("=")
        s[key] = type(s[key])(value)
    n = s["cells"]
    theta = fit(best_known())
    flow = Tunnel(TASK, n, judge.POSITIONS[:2])
    flow.set_outline(outline(theta))
    flow.run(s["develop"])
    saved = flow.state.numpy().copy()

    def mean_drag(points=None, q=None) -> float:
        flow.solid = None
        flow.set_outline(points if points is not None else outline(theta))
        if q is not None:
            flow.wall.assign(q)
        flow.state.assign(saved)
        segments = math.ceil((s["memory"] + s["window"]) / s["segment"])
        history = flow.run(segments * s["segment"])
        return float((bump_weights(len(history) - s["memory"]) @ history[s["memory"] :]).mean())

    flow.state.assign(saved)
    mean, g_wall, _ = flow.gradient(s["memory"], s["window"], s["segment"])
    print(json.dumps({"check": "precision", "real": str(Real), "mean": mean}), flush=True)
    rng = np.random.default_rng(0)
    links = np.argwhere(flow.q > 0.0)
    strongest = links[np.argsort(-np.abs(g_wall[tuple(links.T)]))[:3]]
    for raw_link in [*strongest, *links[rng.choice(len(links), 3, replace=False)]]:
        link = tuple(int(v) for v in raw_link)
        plus, minus = flow.q.copy(), flow.q.copy()
        plus[link] += s["h"]
        minus[link] -= s["h"]
        difference = (mean_drag(q=plus) - mean_drag(q=minus)) / (2 * s["h"])
        print(
            json.dumps(
                {"check": "wall distance", "link": link, "adjoint": g_wall[link], "finite_difference": difference}
            ),
            flush=True,
        )
    vertex = sum(
        crossing_derivatives(TASK, outline(theta), n, offset, flow.q[b], g_wall[b])
        for b, offset in enumerate(flow.positions)
    )
    g = chain_rule(vertex)
    for index, name in [(0, "nose"), (1, "tail"), (2 + 10, "upper station 11"), (2 + INSIDE + 20, "lower station 21")]:
        plus, minus = theta.copy(), theta.copy()
        plus[index] += s["h"]
        minus[index] -= s["h"]
        difference = (mean_drag(points=outline(plus)) - mean_drag(points=outline(minus))) / (2 * s["h"])
        print(
            json.dumps(
                {"check": "outline", "parameter": name, "adjoint": g[index], "finite_difference": difference}
            ),
            flush=True,
        )


def memory(argv: list[str]) -> None:
    """How far back the gradient has to follow the flow, compared with the longest memory."""
    s = settings(argv)
    n = s["cells"]
    theta = fit(best_known())
    flow = Tunnel(TASK, n, judge.POSITIONS)
    flow.set_outline(outline(theta))
    flow.run(int(s["spin_up"] * round(TASK.length * n) / TASK.wind_speed))
    saved = wp.clone(flow.state)
    gradients = {}
    for steps in (500, 1500, 3000, 6000):
        wp.copy(flow.state, saved)
        _mean, g_wall, _ = flow.gradient(steps, s["window"], s["segment"])
        vertex = sum(
            crossing_derivatives(TASK, outline(theta), n, offset, flow.q[b], g_wall[b])
            for b, offset in enumerate(flow.positions)
        )
        gradients[steps] = chain_rule(vertex)
    longest = gradients[max(gradients)]
    for steps, g in gradients.items():
        print(
            json.dumps(
                {
                    "memory": steps,
                    "flow_throughs": steps * TASK.wind_speed / round(TASK.length * n),
                    "norm": float(np.linalg.norm(g)),
                    "nose": g[0],
                    "tail": g[1],
                    "cosine_to_longest": float(g @ longest / np.linalg.norm(g) / np.linalg.norm(longest)),
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    command = sys.argv[1]
    if command == "summary":
        summary(sys.argv[2])
    elif command == "check":
        check(sys.argv[2:])
    elif command == "descend":
        descend(sys.argv[2], sys.argv[3:])
    elif command == "memory":
        memory(sys.argv[2:])
    elif command == "score":
        score(sys.argv[2:])
    elif command == "heights":
        heights(sys.argv[2:])
    else:
        raise SystemExit(__doc__)
