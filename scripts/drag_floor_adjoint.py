# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Differentiable D2Q9 tunnel kernel, checkpointed adjoint tape, and 64-vertex outline parameterisation."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import warp as wp

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from tunnel_taught import geometry, shapes, tunnel  # noqa: E402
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
        wp.launch(
            step,
            dim=self.solid.shape,
            inputs=[src, self.kind, self.wall, self.inlet, *self.rates, t],
            outputs=[dst, drag],
            device=self.device,
        )

    def run(self, steps: int) -> np.ndarray:
        """Run on without a gradient. Returns the drag coefficient [step, position]."""
        drag = wp.zeros((steps, len(self.positions)), dtype=Real, device=self.device)
        for t in range(steps):
            self.launch(self.state, self.other, drag, t)
            self.state, self.other = self.other, self.state
        return drag.numpy() * self.to_drag

    def gradient(self, memory: int, window: int, segment: int) -> tuple[float, np.ndarray, np.ndarray]:
        """The mean drag over the next `window` steps and its gradient with respect to every wall distance."""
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
            self.pool = [
                wp.zeros(self.shape, dtype=Real, device=self.device, requires_grad=True) for _ in range(segment + 1)
            ]
            self.drag = wp.zeros((segment, len(self.positions)), dtype=Real, device=self.device, requires_grad=True)
        weight = np.zeros((total, len(self.positions)))
        weight[memory:] = self.to_drag * bump[:, None] / len(self.positions)
        carried = wp.zeros(self.shape, dtype=Real, device=self.device)
        self.wall.grad.zero_()
        for s in reversed(range(segments)):
            wp.copy(self.pool[0], checkpoints[s])
            for array in self.pool:
                array.grad.zero_()
            self.drag.zero_()
            self.drag.grad.assign(weight[s * segment : (s + 1) * segment])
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
    """d(drag)/d(vertex) [vertex, x or y] for one grid position, from d(drag)/d(wall distance) g."""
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
    denominator, numerator = den[link, edge], num[link, edge]
    w = np.stack([wx[link, edge], wy[link, edge]], axis=1)
    e = np.stack([ex[edge], ey[edge]], axis=1)
    dvec = np.stack([dx[link], dy[link]], axis=1)

    def perp(v):
        return np.stack([v[:, 1], -v[:, 0]], axis=1)

    by_a = (perp(e + w) * denominator[:, None] - numerator[:, None] * perp(dvec)) / (denominator * denominator)[:, None]
    by_b = (-perp(w) * denominator[:, None] + numerator[:, None] * perp(dvec)) / (denominator * denominator)[:, None]
    out = np.zeros((len(a), 2))
    np.add.at(out, edge, weight[match, None] * by_a)
    np.add.at(out, (edge + 1) % len(a), weight[match, None] * by_b)
    return out


def outline(theta: np.ndarray) -> list[list[float]]:
    nose, tail, upper, lower = theta[0], theta[1], theta[2 : 2 + INSIDE], theta[2 + INSIDE :]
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
    return np.concatenate(
        [[gx[NOSE] + (sides * (1.0 - STATIONS)).sum(), gx[TAIL] + (sides * STATIONS).sum()], gy[UPPER], -gy[LOWER]]
    )


def fit(points) -> np.ndarray:
    """The outline of this form closest to a given polygon."""
    p = np.asarray(points, dtype=float)
    front, back = int(np.argmin(p[:, 0])), int(np.argmax(p[:, 0]))
    order = np.roll(np.arange(len(p)), -front)
    cut = int(np.nonzero(order == back)[0][0])
    one, two = p[order[: cut + 1]], p[np.concatenate([order[cut:], order[:1]])]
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
    upper, lower = theta[2 : 2 + INSIDE], theta[2 + INSIDE :]
    short = np.maximum(THINNEST - (upper + lower), 0.0) / 2.0
    theta[2 : 2 + INSIDE] = np.clip(upper + short, -TASK.y_max, TASK.y_max)
    theta[2 + INSIDE :] = np.clip(lower + short, -TASK.y_max, TASK.y_max)
    return theta


def smooth(g: np.ndarray, width: float) -> np.ndarray:
    """A gradient along the stations, smoothed: solve (1 - width^2 d^2/dk^2) s = g, ends held at zero curvature."""
    m = len(g)
    lap = np.diag(np.full(m, -2.0)) + np.diag(np.ones(m - 1), 1) + np.diag(np.ones(m - 1), -1)
    lap[0, 0] = lap[-1, -1] = -1.0
    return np.linalg.solve(np.eye(m) - width * width * lap, g)


def rounded(theta: np.ndarray) -> list[list[float]]:
    """The outline as an answer: four decimals, as the shape family writes them."""
    return [[round(x, 4), round(y, 4)] for x, y in outline(theta)]


def best_known() -> list[list[float]]:
    """The lowest official drag on the board under judge 2: the long search's winner after 2,048 tries."""
    winners = json.loads((ROOT / "results/winners_curse.json").read_text(encoding="utf-8"))["winners"]
    return shapes.outline(np.array(winners["2048"]["params"]), TASK.y_max)


def bare() -> list[list[float]]:
    """The bare cargo, as an outline just around it: a circle of radius 0.51."""
    angle = np.linspace(0.0, 2.0 * np.pi, 64, endpoint=False)
    return np.stack([0.51 * np.cos(angle), 0.51 * np.sin(angle)], axis=1).tolist()


STARTS = {"best": best_known, "bare": bare}
