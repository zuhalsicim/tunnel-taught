"""How low can drag go on the exam's task? Gradient descent on a free outline, with the gradient of the drag
taken through the lattice Boltzmann tunnel by automatic differentiation (NVIDIA Warp).

  python scripts/drag_floor.py check                       # the gradient against finite differences
  python scripts/drag_floor.py memory                      # how far back the gradient must look
  python scripts/drag_floor.py descend best > run.jsonl    # descent from the best known outline
  python scripts/drag_floor.py descend bare > run.jsonl    # descent from the bare cargo
  python scripts/drag_floor.py score run.jsonl ...         # official judge and 48 cells for the end points
  python scripts/drag_floor.py heights run.jsonl ...       # the same outlines in taller tunnels
  python scripts/drag_floor.py summary results/drag_floor  # every figure the README quotes, from a run

The tunnel below is a copy of the judge's time step (src/tunnel_taught/tunnel.py) with three changes, so
that Warp can differentiate it: the force is summed in floating point instead of fixed-point integers,
every step writes to an array of its own while a gradient is taken, and only the drag is kept. The cells,
the wall distances, the inlet, the outlet and the thick air before it are the judge's own (entry 29 of
DECISIONS.md says what was simplified and why).
"""
import itertools
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import geometry, judge, shapes, tunnel  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402
from tunnel_taught.tunnel import CX, CY, KIND_NEAR_WALL, KIND_SOLID, OPP, PAIRS, Real, W, vec9  # noqa: E402

wp.config.log_level = wp.LOG_WARNING

TASK = Task()
# Stations along the outline, as fractions of its length from the nose: cosine spacing, as in shapes.py, so
# that nose and tail get more vertices. 31 inside, plus nose and tail on the axis: 64 vertices, the limit.
STATIONS = 0.5 * (1.0 - np.cos(np.pi * np.arange(1, 32) / 32))
INSIDE = len(STATIONS)
# Vertex numbers: 0 is the tail, 1 to 31 the upper side from tail to nose, 32 the nose, 33 to 63 the lower
# side from nose to tail. UPPER[k] and LOWER[k] are the vertices at station k.
UPPER = np.arange(INSIDE, 0, -1)
LOWER = np.arange(INSIDE + 2, 2 * INSIDE + 2)
NOSE, TAIL = INSIDE + 1, 0
# The thinnest the outline may get anywhere, in cargo diameters: well clear of edges lying on each other.
THINNEST = 0.01
# A crossing counts as the wall of a link when it gives the judge's wall distance to this tolerance.
SAME_WALL = 1e-7


@wp.kernel
def step(
    src: wp.array4d[Real],
    kind: wp.array3d[wp.uint8],
    wall: wp.array4d[Real],
    inlet: wp.array[Real],
    rate_even: wp.array[Real],
    rate_odd: wp.array[Real],
    t: int,
    dst: wp.array4d[Real],
    drag: wp.array2d[Real],
):
    """The judge's time step for the open tunnel, differentiable: tunnel.step without the fixed-point sum,
    the lift and the check for blown-up flow."""
    b, j, i = wp.tid()
    cell = kind[b, j, i]
    if cell == KIND_SOLID:
        return
    near = cell == KIND_NEAR_WALL
    ny = src.shape[2]
    nx = src.shape[3]
    h = vec9()
    h[0] = src[b, 0, j, i]
    fx = Real(0.0)
    for k in range(1, 9):
        o = OPP[k]
        q = Real(0.0)
        if near:
            q = wall[b, o - 1, j, i]
        si = i - CX[k]
        if q > Real(0.0):
            out = src[b, o, j, i]
            if q < Real(0.5):
                behind = src[b, o, (j + CY[k] + ny) % ny, i + CX[k]]
                h[k] = Real(2.0) * q * out + (Real(1.0) - Real(2.0) * q) * behind
            else:
                h[k] = (out + (Real(2.0) * q - Real(1.0)) * src[b, k, j, i]) / (Real(2.0) * q)
            fx += Real(CX[o]) * (out + h[k])
        elif si >= 0 and si < nx:
            h[k] = src[b, k, (j - CY[k] + ny) % ny, si]
    if i == 0:
        u = inlet[j]
        rho_in = (Real(1.0) + h[0] + h[2] + h[4] + Real(2.0) * (h[3] + h[6] + h[7])) / (Real(1.0) - u)
        h[1] = h[3] + Real(2.0) * rho_in * u / Real(3.0)
        h[5] = h[7] - Real(0.5) * (h[2] - h[4]) + rho_in * u / Real(6.0)
        h[8] = h[6] + Real(0.5) * (h[2] - h[4]) + rho_in * u / Real(6.0)
    if i == nx - 1:
        u_out = h[0] + h[2] + h[4] + Real(2.0) * (h[1] + h[5] + h[8])
        h[3] = h[1] - Real(2.0) * u_out / Real(3.0)
        h[7] = h[5] + Real(0.5) * (h[2] - h[4]) - u_out / Real(6.0)
        h[6] = h[8] - Real(0.5) * (h[2] - h[4]) - u_out / Real(6.0)
    drho = h[0] + h[1] + h[2] + h[3] + h[4] + h[5] + h[6] + h[7] + h[8]
    rho = Real(1.0) + drho
    ux = (h[1] - h[3] + h[5] - h[6] - h[7] + h[8]) / rho
    uy = (h[2] - h[4] + h[5] + h[6] - h[7] - h[8]) / rho
    usq = Real(1.5) * (ux * ux + uy * uy)
    om_p = rate_even[i]
    om_m = rate_odd[i]
    dst[b, 0, j, i] = h[0] - om_p * (h[0] - W[0] * (drho - rho * usq))
    for p in range(4):
        a = PAIRS[p]
        o = OPP[a]
        cu = Real(3.0) * (Real(CX[a]) * ux + Real(CY[a]) * uy)
        even = om_p * (Real(0.5) * (h[a] + h[o]) - W[a] * (drho + rho * (Real(0.5) * cu * cu - usq)))
        odd = om_m * (Real(0.5) * (h[a] - h[o]) - W[a] * rho * cu)
        dst[b, a, j, i] = h[a] - even - odd
        dst[b, o, j, i] = h[o] - even + odd
    if near:
        wp.atomic_add(drag, t, b, fx)


class Tunnel:
    """One outline at several grid positions, run as one batch. The flow is kept from one outline to the
    next, so a slightly changed outline starts from the flow around the one before."""

    def __init__(self, task: Task, n: int, positions, device=None):
        self.task, self.n, self.positions = task, n, list(positions)
        self.device = wp.get_device(device)
        rate_even, rate_odd = tunnel.relaxation_rates(task, n)
        nx, ny = round(task.length * n), round(task.height * n)
        u = task.wind_speed
        # The judge's start: the wind everywhere and a 1 % side wind that varies along the tunnel.
        side = 0.01 * u * np.sin(4.0 * math.pi * (np.arange(nx) + 0.5) / nx)
        cu = 3.0 * (geometry.CX[:, None, None] * u + geometry.CY[:, None, None] * side[None, None, :])
        cu = np.broadcast_to(cu, (9, ny, nx))
        self.start = np.array(tunnel.WEIGHTS)[:, None, None] * (cu + 0.5 * cu * cu - 1.5 * (u * u + side * side))
        self.shape = (len(self.positions), 9, ny, nx)
        with wp.ScopedDevice(self.device):
            self.inlet = wp.array(np.full(ny, u), dtype=Real)
            self.rates = [wp.array(rate, dtype=Real) for rate in (rate_even, rate_odd)]
            self.state = wp.array(np.ascontiguousarray(np.broadcast_to(self.start, self.shape)), dtype=Real)
            self.other = wp.zeros_like(self.state)
        self.solid = None
        self.pool = []
        # Drag coefficient per unit of the summed force, as in tunnel.coefficients.
        self.to_drag = 2.0 / (u * u * n)

    def set_outline(self, points) -> None:
        """New cells and wall distances. A cell that was solid and is now air starts from the judge's start."""
        lattices = [tunnel.lattice(self.task, points, self.n, "curved", offset) for offset in self.positions]
        kind = np.stack([k for k, _ in lattices]).astype(np.uint8)
        self.q = np.stack([q for _, q in lattices])
        solid = kind == tunnel.SOLID
        if self.solid is not None and (opened := self.solid & ~solid).any():
            state = self.state.numpy()
            b, j, i = np.nonzero(opened)
            state[b, :, j, i] = self.start[:, j, i].T
            self.state.assign(state)
        self.solid = solid
        with wp.ScopedDevice(self.device):
            self.kind = wp.array(kind, dtype=wp.uint8)
            self.wall = wp.array(self.q, dtype=Real, requires_grad=True)

    def launch(self, src, dst, drag, t: int) -> None:
        wp.launch(step, dim=self.solid.shape, inputs=[src, self.kind, self.wall, self.inlet, *self.rates, t],
                  outputs=[dst, drag], device=self.device)

    def run(self, steps: int) -> np.ndarray:
        """Run on without a gradient. Returns the drag coefficient [step, position]."""
        drag = wp.zeros((steps, len(self.positions)), dtype=Real, device=self.device)
        for t in range(steps):
            self.launch(self.state, self.other, drag, t)
            self.state, self.other = self.other, self.state
        return drag.numpy() * self.to_drag

    def gradient(self, memory: int, window: int, segment: int) -> tuple[float, np.ndarray, np.ndarray]:
        """The mean drag over the next `window` steps and its gradient with respect to every wall distance.

        The gradient follows the flow back over the window and `memory` steps before it, and no further:
        the flow at the start of that stretch is taken as given. The steps are run in segments; the state at
        the start of each is kept, and while the gradient goes back through a segment, that segment is run
        once more with an array for every step (checkpointing).

        The window is weighted, not cut: a smooth bump that is zero at both ends. A plain mean over a stretch
        that does not hold whole shedding periods depends on where the stretch ends; the bump's mean hardly
        does, so the drag of one outline does not jump from step to step with the phase of the wake.
        Returns the weighted mean drag over all positions, its gradient, and the mean per position."""
        segments = math.ceil((memory + window) / segment)
        total = segments * segment
        window = total - memory
        checkpoints, history = [], []
        for _ in range(segments):
            checkpoints.append(wp.clone(self.state))
            history.append(self.run(segment))
        history = np.concatenate(history)
        bump = bump_weights(window)
        by_position = bump @ history[memory:]
        if not self.pool or self.pool[0].shape != self.shape or len(self.pool) != segment + 1:
            self.pool = [wp.zeros(self.shape, dtype=Real, device=self.device, requires_grad=True)
                         for _ in range(segment + 1)]
            self.drag = wp.zeros((segment, len(self.positions)), dtype=Real, device=self.device,
                                 requires_grad=True)
        # d mean / d (summed force at step t, position b): 1 / (window * positions) times to_drag, inside the window.
        weight = np.zeros((total, len(self.positions)))
        weight[memory:] = self.to_drag * bump[:, None] / len(self.positions)
        carried = wp.zeros(self.shape, dtype=Real, device=self.device)
        self.wall.grad.zero_()
        for s in reversed(range(segments)):
            wp.copy(self.pool[0], checkpoints[s])
            for array in self.pool:
                array.grad.zero_()
            self.drag.zero_()
            self.drag.grad.assign(weight[s * segment:(s + 1) * segment])
            tape = wp.Tape()
            with tape:
                for t in range(segment):
                    self.launch(self.pool[t], self.pool[t + 1], self.drag, t)
            wp.copy(self.pool[segment].grad, carried)
            tape.backward()
            wp.copy(carried, self.pool[0].grad)
        return float(by_position.mean()), self.wall.grad.numpy().astype(np.float64), by_position


def bump_weights(steps: int) -> np.ndarray:
    """exp(-1 / (s (1 - s))) over the window, s from 0 to 1, summing to one."""
    s = (np.arange(steps) + 0.5) / steps
    w = np.exp(-1.0 / (s * (1.0 - s)))
    return w / w.sum()


def crossing_derivatives(task: Task, points, n: int, offset, q: np.ndarray, g: np.ndarray) -> np.ndarray:
    """d(drag)/d(vertex) [vertex, x or y] for one grid position, from d(drag)/d(wall distance) g.

    A wall distance is where the link from a cell centre first crosses the outline. Where that crossing is
    on edge a -> b, it moves with a and b by the rule of cross products; where it is on a cargo circle, or
    the judge put the wall halfway for want of a cell behind it, it does not move with the outline."""
    x, y = geometry.cell_centres(task, n, offset)
    d, rows, cols = np.nonzero(q > 0.0)
    weight = g[d, rows, cols]
    keep = weight != 0.0
    d, rows, cols, weight = d[keep], rows[keep], cols[keep], weight[keep]
    direction = d + 1
    px, py = x[cols], y[rows]
    dx, dy = geometry.CX[direction] / n, geometry.CY[direction] / n
    a = np.asarray(points, dtype=float)
    b = np.roll(a, -1, axis=0)
    ex, ey = (b - a)[:, 0], (b - a)[:, 1]
    with np.errstate(divide="ignore", invalid="ignore"):
        wx, wy = a[None, :, 0] - px[:, None], a[None, :, 1] - py[:, None]
        den = dx[:, None] * ey - dy[:, None] * ex
        num = wx * ey - wy * ex
        t = num / den
        s = (wx * dy[:, None] - wy * dx[:, None]) / den
        slack = geometry.EDGE_SLACK
        hit = (t > slack) & (t <= 1.0 + slack) & (s >= -slack) & (s <= 1.0 + slack)
    t = np.where(hit, t, np.inf)
    edge = np.argmin(t, axis=1)
    link = np.arange(len(edge))
    first = t[link, edge]
    match = np.isfinite(first) & (np.abs(np.clip(first, geometry.Q_MIN, 1.0) - q[d, rows, cols]) < SAME_WALL)
    link, edge = link[match], edge[match]
    D, N = den[link, edge], num[link, edge]
    w = np.stack([wx[link, edge], wy[link, edge]], axis=1)
    e = np.stack([ex[edge], ey[edge]], axis=1)
    dvec = np.stack([dx[link], dy[link]], axis=1)

    def perp(v):  # gradient of (delta x v) with respect to delta
        return np.stack([v[:, 1], -v[:, 0]], axis=1)

    by_a = (perp(e + w) * D[:, None] - N[:, None] * perp(dvec)) / (D * D)[:, None]
    by_b = (-perp(w) * D[:, None] + N[:, None] * perp(dvec)) / (D * D)[:, None]
    out = np.zeros((len(a), 2))
    np.add.at(out, edge, weight[match, None] * by_a)
    np.add.at(out, (edge + 1) % len(a), weight[match, None] * by_b)
    return out


# ---- The outline: nose and tail on the axis, the height of the upper and the lower side at 31 stations.

def outline(theta: np.ndarray) -> list[list[float]]:
    nose, tail, upper, lower = theta[0], theta[1], theta[2:2 + INSIDE], theta[2 + INSIDE:]
    xs = nose + (tail - nose) * STATIONS
    points = np.zeros((2 * INSIDE + 2, 2))
    points[TAIL] = (tail, 0.0)
    points[NOSE] = (nose, 0.0)
    points[UPPER] = np.stack([xs, upper], axis=1)
    points[LOWER] = np.stack([xs, -lower], axis=1)
    return points.tolist()


def chain_rule(vertex: np.ndarray) -> np.ndarray:
    """d(drag)/d(theta) from d(drag)/d(vertex)."""
    gx, gy = vertex[:, 0], vertex[:, 1]
    sides = gx[UPPER] + gx[LOWER]
    return np.concatenate([[gx[NOSE] + (sides * (1.0 - STATIONS)).sum(), gx[TAIL] + (sides * STATIONS).sum()],
                           gy[UPPER], -gy[LOWER]])


def fit(points) -> np.ndarray:
    """The outline of this form closest to a given polygon: nose and tail at its ends along the wind, the
    sides read off it at the stations."""
    p = np.asarray(points, dtype=float)
    front, back = int(np.argmin(p[:, 0])), int(np.argmax(p[:, 0]))
    order = np.roll(np.arange(len(p)), -front)
    cut = int(np.nonzero(order == back)[0][0])
    one, two = p[order[:cut + 1]], p[np.concatenate([order[cut:], order[:1]])]
    upper, lower = (one, two) if one[:, 1].mean() > two[:, 1].mean() else (two, one)
    nose, tail = p[front, 0], p[back, 0]
    xs = nose + (tail - nose) * STATIONS

    def side(chain):
        chain = chain[np.argsort(chain[:, 0], kind="stable")]
        return np.interp(xs, chain[:, 0], chain[:, 1])

    return project(np.concatenate([[nose, tail], side(upper), -side(lower)]))


def project(theta: np.ndarray) -> np.ndarray:
    """Into the build box, with every station at least THINNEST thick."""
    theta = theta.copy()
    theta[0] = np.clip(theta[0], TASK.x_min, -0.3)
    theta[1] = np.clip(theta[1], 0.3, TASK.x_max)
    upper, lower = theta[2:2 + INSIDE], theta[2 + INSIDE:]
    short = np.maximum(THINNEST - (upper + lower), 0.0) / 2.0
    theta[2:2 + INSIDE] = np.clip(upper + short, -TASK.y_max, TASK.y_max)
    theta[2 + INSIDE:] = np.clip(lower + short, -TASK.y_max, TASK.y_max)
    return theta


def smooth(g: np.ndarray, width: float) -> np.ndarray:
    """A gradient along the stations, smoothed: solve (1 - width^2 d^2/dk^2) s = g, ends held at zero
    curvature. The wall distances see the outline cell by cell, so the raw gradient has a ripple from
    vertex to vertex that is the grid's, not the air's."""
    m = len(g)
    lap = np.diag(np.full(m, -2.0)) + np.diag(np.ones(m - 1), 1) + np.diag(np.ones(m - 1), -1)
    lap[0, 0] = lap[-1, -1] = -1.0
    return np.linalg.solve(np.eye(m) - width * width * lap, g)


def rounded(theta: np.ndarray) -> list[list[float]]:
    """The outline as an answer: four decimals, as the shape family writes them."""
    return [[round(x, 4), round(y, 4)] for x, y in outline(theta)]


# ---- The starts.

def best_known() -> list[list[float]]:
    """The lowest official drag on the board under judge 2: the long search's winner after 2,048 tries."""
    winners = json.loads((ROOT / "results/winners_curse.json").read_text(encoding="utf-8"))["winners"]
    return shapes.outline(np.array(winners["2048"]["params"]), TASK.y_max)


def bare() -> list[list[float]]:
    """The bare cargo, as an outline just around it: a circle of radius 0.51."""
    angle = np.linspace(0.0, 2.0 * np.pi, 64, endpoint=False)
    return np.stack([0.51 * np.cos(angle), 0.51 * np.sin(angle)], axis=1).tolist()


STARTS = {"best": best_known, "bare": bare}


# ---- Commands.

def settings(argv: list[str]) -> dict:
    """key=value pairs from the command line over the defaults of a descent at the official grid."""
    out = {
        "cells": judge.OFFICIAL_CELLS, "steps": 60, "spin_up": 4.0, "settle": 4000, "memory": 3000,
        "window": 8000, "segment": 100, "step": 0.02, "end_step": 0.004, "smooth": 2.0,
        "momentum": 0.7, "hours": 0.0,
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
    # The flow around the start develops for the judge's first half: spin_up flow-throughs.
    flow.run(int(s["spin_up"] * round(TASK.length * n) / TASK.wind_speed))
    velocity = np.zeros_like(theta)
    for k in range(s["steps"] + 1):
        flow.set_outline(outline(theta))
        flow.run(s["settle"])
        mean, g_wall, by_position = flow.gradient(s["memory"], s["window"], s["segment"])
        if not math.isfinite(mean):
            raise SystemExit(f"step {k}: the flow blew up")
        vertex = sum(crossing_derivatives(TASK, outline(theta), n, offset, flow.q[b], g_wall[b])
                     for b, offset in enumerate(flow.positions))
        g = chain_rule(vertex)
        print(json.dumps({"start": start, "step": k, "drag": mean, "drag_by_position":
                          by_position.tolist(), "gradient": g.tolist(),
                          "theta": theta.tolist(), "points": rounded(theta), "seconds": round(time.time() - clock, 1),
                          "settings": s}), flush=True)
        # A time budget (hours > 0) ends the descent early with the step it has, so a session with a
        # time limit keeps its output.
        if k == s["steps"] or (s["hours"] and time.time() - clock > 3600.0 * s["hours"]):
            break
        # One step: the sides move by at most `step` diameters, along the smoothed gradient; nose and
        # tail by at most `step` each. The step shrinks geometrically to end_step.
        size = s["step"] * (s["end_step"] / s["step"]) ** (k / max(s["steps"] - 1, 1))
        sides = np.concatenate([smooth(g[2:2 + INSIDE], s["smooth"]), smooth(g[2 + INSIDE:], s["smooth"])])
        direction = np.concatenate([g[:2] / np.maximum(np.abs(g[:2]), 1e-12),
                                    sides / max(np.abs(sides).max(), 1e-12)])
        velocity = s["momentum"] * velocity + (1.0 - s["momentum"]) * direction
        theta = project(theta - size * velocity / max(np.abs(velocity).max(), 1e-12))
        if geometry.check(TASK, rounded(theta)) is not None:
            raise SystemExit(f"step {k}: {geometry.check(TASK, rounded(theta))}")


def check(argv: list[str]) -> None:
    """The gradient of the tunnel against finite differences, in double precision on a coarse grid: for a
    few wall distances one at a time, and for nose, tail and two stations of the outline."""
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
        return float((bump_weights(len(history) - s["memory"]) @ history[s["memory"]:]).mean())

    flow.state.assign(saved)
    mean, g_wall, _ = flow.gradient(s["memory"], s["window"], s["segment"])
    print(json.dumps({"check": "precision", "real": str(Real), "mean": mean}), flush=True)
    rng = np.random.default_rng(0)
    links = np.argwhere(flow.q > 0.0)
    strongest = links[np.argsort(-np.abs(g_wall[tuple(links.T)]))[:3]]
    for link in [*strongest, *links[rng.choice(len(links), 3, replace=False)]]:
        link = tuple(int(v) for v in link)
        plus, minus = flow.q.copy(), flow.q.copy()
        plus[link] += s["h"]
        minus[link] -= s["h"]
        difference = (mean_drag(q=plus) - mean_drag(q=minus)) / (2 * s["h"])
        print(json.dumps({"check": "wall distance", "link": link, "adjoint": g_wall[link],
                          "finite_difference": difference}), flush=True)
    vertex = sum(crossing_derivatives(TASK, outline(theta), n, offset, flow.q[b], g_wall[b])
                 for b, offset in enumerate(flow.positions))
    g = chain_rule(vertex)
    for index, name in [(0, "nose"), (1, "tail"), (2 + 10, "upper station 11"), (2 + INSIDE + 20, "lower station 21")]:
        plus, minus = theta.copy(), theta.copy()
        plus[index] += s["h"]
        minus[index] -= s["h"]
        difference = (mean_drag(points=outline(plus)) - mean_drag(points=outline(minus))) / (2 * s["h"])
        print(json.dumps({"check": "outline", "parameter": name, "adjoint": g[index],
                          "finite_difference": difference}), flush=True)


def memory(argv: list[str]) -> None:
    """How far back the gradient has to follow the flow: the gradient of the best known outline with
    different memories, from the same developed flow, compared with the longest one."""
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
        mean, g_wall, _ = flow.gradient(steps, s["window"], s["segment"])
        vertex = sum(crossing_derivatives(TASK, outline(theta), n, offset, flow.q[b], g_wall[b])
                     for b, offset in enumerate(flow.positions))
        gradients[steps] = chain_rule(vertex)
    longest = gradients[max(gradients)]
    for steps, g in gradients.items():
        print(json.dumps({"memory": steps, "flow_throughs": steps * TASK.wind_speed / round(TASK.length * n),
                          "norm": float(np.linalg.norm(g)), "nose": g[0], "tail": g[1],
                          "cosine_to_longest": float(g @ longest / np.linalg.norm(g) / np.linalg.norm(longest))}),
              flush=True)


def board() -> dict[str, list[list[float] | None]]:
    """The outlines the floor is held against: the bare cargo, the long search's winner and the best
    attempts of the taught model and of Claude Fable."""
    out: dict[str, list[list[float]] | None] = {"bare cargo": None, "long search, 2,048 tries": best_known()}
    for name in ("lfm3-1.7b-grpo", "claude-fable"):
        text = (ROOT / f"results/exam/{name}.jsonl").read_text(encoding="utf-8")
        rows = [json.loads(line) for line in text.splitlines()]
        out[name] = min((r for r in rows if r.get("ok") and r.get("drag")), key=lambda r: r["drag"])["points"]
    return out


def ends(files: list[str], last: int) -> dict[str, list[list[float]]]:
    """The start and the last `last` steps of every descent."""
    parsed = []
    for name in files:
        rows = [json.loads(line) for line in Path(name).read_text(encoding="utf-8").splitlines() if line.strip()]
        if rows:
            parsed.append((name, rows))
    starts = [rows[0]["start"] for _, rows in parsed]
    out = {}
    for idx, (name, rows) in enumerate(parsed):
        start = rows[0]["start"]
        label = f"{start} [{Path(name).stem}]" if starts.count(start) > 1 else start
        if f"{label}: start" in out:
            label = f"{label}#{idx}"
        out[f"{label}: start"] = rows[0]["points"]
        for row in rows[-last:]:
            out[f"{label}: step {row['step']}"] = row["points"]
    return out


def _reference_summary(results: list[dict]) -> dict:
    """Mean drag across positions when every position was stable, otherwise the failed results."""
    if all(r.get("ok") and "drag" in r for r in results):
        drags = [r["drag"] for r in results]
        return {"ok": True, "drag": sum(drags) / len(drags), "drag_by_position": drags}
    return {"ok": False, "results": results}


def score(files: list[str]) -> None:
    """The official judge and the 48-cell reference (curved walls, the first two positions, as in entry 8)
    for the board's outlines and the ends of the descents."""
    shapes_ = {**board(), **ends(files, 5)}
    names, outlines = list(shapes_), list(shapes_.values())
    official = judge.official(TASK, outlines)
    reference = [tunnel.simulate(TASK, outlines, 48, "curved", None, offset) for offset in judge.POSITIONS[:2]]
    for k, name in enumerate(names):
        ref_summary = _reference_summary([runs[k] for runs in reference])
        print(json.dumps({"shape": name, "points": outlines[k], "official": official[k],
                          "reference_48": ref_summary}), flush=True)


def heights(files: list[str]) -> None:
    """Blockage: the bare cargo, the long search's winner and the descents' last outlines in tunnels 10, 20
    and 40 diameters tall, at the official grid and its first two positions. The tunnel is periodic across,
    so its height is the distance to the next body of an endless row."""
    shapes_ = {"bare cargo": None, "long search, 2,048 tries": best_known(), **ends(files, 1)}
    shapes_ = {name: points for name, points in shapes_.items() if not name.endswith(": start")}
    for height in (10.0, 20.0, 40.0):
        task = Task(height=height)
        runs = [tunnel.simulate(task, list(shapes_.values()), judge.OFFICIAL_CELLS, "curved", None, offset)
                for offset in judge.POSITIONS[:2]]
        for k, name in enumerate(shapes_):
            summary = _reference_summary([run[k] for run in runs])
            print(json.dumps({"height": height, "shape": name, **summary}), flush=True)


def corner(points: list[list[float]], vertex: int) -> float:
    """The angle of the outline at one vertex, in degrees, between the edges to its two neighbours."""
    x, y = points[vertex]
    (xa, ya), (xb, yb) = points[vertex - 1], points[(vertex + 1) % len(points)]
    u, v = np.array([xa - x, ya - y]), np.array([xb - x, yb - y])
    return math.degrees(math.acos(float(u @ v / np.linalg.norm(u) / np.linalg.norm(v))))


def summary(folder: str) -> None:
    """Every figure the README and the paper quote, from the files of one run (results/drag_floor/), and
    from the CMA-ES search under the official judge when the folder holds it (cma/verified.json)."""
    here = Path(folder)

    def rows(name: str) -> list[dict]:
        return [json.loads(line) for line in (here / name).read_text(encoding="utf-8").splitlines() if line.strip()]

    checks = [r for r in rows("check.jsonl") if "adjoint" in r]
    out: dict = {"check": {"compared": len(checks), "largest_relative_difference": max(
        abs(r["adjoint"] - r["finite_difference"]) / abs(r["finite_difference"]) for r in checks)}}
    out["memory"] = {str(r["memory"]): r["cosine_to_longest"] for r in rows("memory.jsonl")}
    scored = {r["shape"]: r for r in rows("score.jsonl")}
    out["board"] = {name: {"official": scored[name]["official"]["drag"],
                           "official_spread": scored[name]["official"]["spread"],
                           "reference_48": scored[name]["reference_48"]["drag"]}
                    for name in ("bare cargo", "long search, 2,048 tries", "lfm3-1.7b-grpo", "claude-fable")}
    out["descents"] = {}
    for start in ("best", "bare"):
        steps = rows(f"descent_{start}.jsonl")
        # Whether the gradient foresaw the next step: its predicted change of the window drag (gradient times
        # the move) against the change measured at the next step.
        moves = [(float(np.dot(x["gradient"], np.subtract(y["theta"], x["theta"]))), y["drag"] - x["drag"])
                 for x, y in itertools.pairwise(steps)]
        late = moves[-20:]
        ends_ = [scored[f"{start}: step {r['step']}"] for r in steps[-5:]]
        official = [e["official"]["drag"] for e in ends_]
        out["descents"][start] = {
            "steps": steps[-1]["step"], "minutes": steps[-1]["seconds"] / 60,
            "window_drag_first": steps[0]["drag"], "window_drag_lowest": min(r["drag"] for r in steps),
            "window_drag_last": steps[-1]["drag"],
            "official_start": scored[f"{start}: start"]["official"]["drag"],
            "official_last_five_mean": float(np.mean(official)), "official_last_five_lowest": min(official),
            "official_last_five_highest": max(official),
            "reference_48_last_five_mean": float(np.mean([e["reference_48"]["drag"] for e in ends_])),
            "sign_agreement": sum((p < 0) == (a < 0) for p, a in moves), "moves": len(moves),
            "first_five_predicted": [p for p, _ in moves[:5]], "first_five_measured": [a for _, a in moves[:5]],
            "late_sign_agreement": sum((p < 0) == (a < 0) for p, a in late), "late_moves": len(late),
            "late_median_predicted": float(np.median([abs(p) for p, _ in late])),
            "late_median_measured": float(np.median([abs(a) for _, a in late])),
            "corners": {when: {"nose": corner(r["points"], NOSE), "tail": corner(r["points"], TAIL),
                               "length": r["theta"][1] - r["theta"][0]}
                        for when, r in (("start", steps[0]), ("end", steps[-1]))}}
    tall = rows("heights.jsonl")
    out["heights"] = {f"{r['height']:g}": {} for r in tall}
    for r in tall:
        bare_ = next(t["drag"] for t in tall if t["height"] == r["height"] and t["shape"] == "bare cargo")
        out["heights"][f"{r['height']:g}"][r["shape"]] = {"drag": r["drag"], "to_bare": r["drag"] / bare_}
    best = out["board"]["long search, 2,048 tries"]
    found = {"descent": min(d["official_last_five_lowest"] for d in out["descents"].values())}
    if (here / "cma/verified.json").exists():
        searched = json.loads((here / "cma/verified.json").read_text(encoding="utf-8"))
        cma = [r for r in searched if r["name"].startswith("cma-")]
        # The judge refuses a shape whose positions fail or disagree; a refused result has no drag.
        scored_ = [r for r in cma if r["official"].get("ok") and "drag" in r["official"]]
        out["cma"] = {"candidates": len(cma), "scored": len(scored_)}
        if scored_:
            lowest = min(scored_, key=lambda r: r["official"]["drag"])
            out["cma"] |= {"lowest": lowest["name"], "official": lowest["official"]["drag"],
                           "official_spread": lowest["official"]["spread"],
                           "reference_48": lowest["reference_48"].get("drag")}
            found["cma"] = lowest["official"]["drag"]
    out["gap"] = {"board_best": best["official"], "board_best_spread": best["official_spread"],
                  "lowest_found": found, "board_best_minus_lowest": best["official"] - min(found.values())}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "summary":
        summary(sys.argv[2])
        sys.exit()
    if command == "check":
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
