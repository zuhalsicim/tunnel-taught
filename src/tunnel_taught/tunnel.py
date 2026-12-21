# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The referee: a batch of shapes in a 2D lattice Boltzmann wind tunnel, scored by drag.

D2Q9 lattice, two relaxation times, fixed-velocity inlet and fixed-pressure outlet (Zou and He),
periodic top and bottom. Deterministic on a given device: no random numbers, and the same score for any
batch size."""
import math
import os

import numpy as np
import warp as wp

from . import geometry
from .geometry import Offset, Polygon
from .tasks import Task

# One alias sets the precision of the whole solver. Single is the default because it is what a laptop GPU
# runs fast; the environment switch gives a double-precision reference run without touching the code.
Real = wp.float64 if os.environ.get("TUNNEL_TAUGHT_DOUBLE") else wp.float32

vec9 = wp.types.vector(length=9, dtype=Real)
vec9i = wp.types.vector(length=9, dtype=wp.int32)
CX = wp.constant(vec9i(*geometry.CX.tolist()))
CY = wp.constant(vec9i(*geometry.CY.tolist()))
OPP = wp.constant(vec9i(*geometry.OPP.tolist()))
WEIGHTS = (4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36)
W = wp.constant(vec9(*WEIGHTS))
# One direction of each opposite pair; the collision treats a pair together.
PAIRS = wp.constant(wp.vec4i(1, 2, 5, 6))

# Cell kinds. Only cells next to a wall read the wall-distance array, so most cells touch one byte instead.
FLUID, NEAR_WALL, SOLID = 0, 1, 2
KIND_NEAR_WALL = wp.constant(wp.uint8(NEAR_WALL))
KIND_SOLID = wp.constant(wp.uint8(SOLID))

# Forces are summed as fixed-point integers: integer adds give the same total in any thread order, so a
# score is identical run to run and for any batch size. 2^-40 is far below single-precision rounding.
FORCE_BITS = 40
FORCE_SCALE = wp.constant(wp.float64(2.0**FORCE_BITS))
# A cell force this large means the flow has blown up; refusing it also keeps the integer sum in range.
FORCE_LIMIT = wp.constant(Real(1.0))
# Steps recorded into one replayable graph, so Python is not in the loop for every step.
BLOCK = 200
# The Reynolds number the air has at the outlet, at the end of the damping stretch.
DAMPING_REYNOLDS = 4.0


@wp.kernel(enable_backward=False)  # no gradients are needed, so no adjoint code is generated
def step(
    src: wp.array4d[Real],
    kind: wp.array3d[wp.uint8],
    wall: wp.array4d[Real],
    inlet: wp.array[Real],
    rate_even: wp.array[Real],
    rate_odd: wp.array[Real],
    t: int,
    wall_row: int,
    dst: wp.array4d[Real],
    force: wp.array3d[wp.int64],
    unstable: wp.array[wp.int32],
):
    """One time step for one cell: stream, boundary rules, collide. Populations are stored as the difference
    to the rest weights, which keeps single precision accurate at low speed. src holds the populations
    after the previous collision, so everything the wall rule needs is already there."""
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
    fy = Real(0.0)
    for k in range(1, 9):
        o = OPP[k]
        q = Real(0.0)
        if near:
            q = wall[b, o - 1, j, i]
        si = i - CX[k]
        if q > Real(0.0):
            # Wall on the link against k: the population that left along o comes back along k. Interpolating
            # with the wall distance q (Bouzidi) puts the wall where the outline is; q = 1/2 is plain
            # halfway bounce-back in both formulas.
            out = src[b, o, j, i]
            if q < Real(0.5):
                behind = src[b, o, (j + CY[k] + ny) % ny, i + CX[k]]
                h[k] = Real(2.0) * q * out + (Real(1.0) - Real(2.0) * q) * behind
            else:
                h[k] = (out + (Real(2.0) * q - Real(1.0)) * src[b, k, j, i]) / (Real(2.0) * q)
            # Momentum handed to the body. The rest weights are left out: over a closed body they cancel.
            # Links that end in the wall row of a channel push on the channel, not on the body.
            if (j + CY[o] + ny) % ny != wall_row:
                fx += Real(CX[o]) * (out + h[k])
                fy += Real(CY[o]) * (out + h[k])
        elif si >= 0 and si < nx:
            h[k] = src[b, k, (j - CY[k] + ny) % ny, si]
    if i == 0:
        # Inlet: fixed velocity. The three populations that would come from outside follow from the rest.
        u = inlet[j]
        rho_in = (Real(1.0) + h[0] + h[2] + h[4] + Real(2.0) * (h[3] + h[6] + h[7])) / (Real(1.0) - u)
        h[1] = h[3] + Real(2.0) * rho_in * u / Real(3.0)
        h[5] = h[7] - Real(0.5) * (h[2] - h[4]) + rho_in * u / Real(6.0)
        h[8] = h[6] + Real(0.5) * (h[2] - h[4]) + rho_in * u / Real(6.0)
    if i == nx - 1:
        # Outlet: fixed pressure (density 1); the outflow speed follows from the known populations.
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
        # Two relaxation times: the even and the odd part of an opposite pair relax at different rates.
        a = PAIRS[p]
        o = OPP[a]
        cu = Real(3.0) * (Real(CX[a]) * ux + Real(CY[a]) * uy)
        even = om_p * (Real(0.5) * (h[a] + h[o]) - W[a] * (drho + rho * (Real(0.5) * cu * cu - usq)))
        odd = om_m * (Real(0.5) * (h[a] - h[o]) - W[a] * rho * cu)
        dst[b, a, j, i] = h[a] - even - odd
        dst[b, o, j, i] = h[o] - even + odd
    if near:
        if wp.abs(fx) < FORCE_LIMIT and wp.abs(fy) < FORCE_LIMIT:
            wp.atomic_add(force, t, b, 0, wp.int64(wp.float64(fx) * FORCE_SCALE))
            wp.atomic_add(force, t, b, 1, wp.int64(wp.float64(fy) * FORCE_SCALE))
        else:
            unstable[b] = 1


def lattice(task: Task, shape: Polygon | None, n: int, walls: str, offset: Offset) -> tuple[np.ndarray, np.ndarray]:
    """Cell kinds [row, column] and wall distances [direction - 1, row, column] for one shape."""
    solid = geometry.rasterise(task, shape, n, offset)
    q = geometry.wall_distances(task, shape, n, solid, offset)
    if walls == "staircase":
        q[q > 0.0] = 0.5
    for d in range(1, 9):
        # Below 1/2 the wall rule reads the cell one link further from the wall; where that cell is solid,
        # outside the tunnel or behind a wall of its own, the link falls back to halfway bounce-back.
        no_cell_behind = ~geometry.neighbour(~solid, geometry.OPP[d]) | (q[geometry.OPP[d] - 1] > 0.0)
        q[d - 1][(q[d - 1] > 0.0) & (q[d - 1] < 0.5) & no_cell_behind] = 0.5
    kind = np.where(solid, SOLID, np.where(q.any(axis=0), NEAR_WALL, FLUID))
    return kind, q


def relaxation_rates(task: Task, n: int) -> tuple[np.ndarray, np.ndarray]:
    """The rates of the even and the odd parts, per column. Over the last `damping_length` before the outlet
    the viscosity rises with the square of the way into that stretch, until the Reynolds number is
    DAMPING_REYNOLDS at the outlet. The outlet fixes the pressure, and a wake that arrives there with its
    vortices at full strength made runs of tall bodies fail; the thick air wears the vortices down first
    (entry 16 of DECISIONS.md)."""
    nx = round(task.length * n)
    way_in = np.zeros(nx)
    if task.damping_length:
        way_in = np.clip((np.arange(nx) + 0.5 - nx) / (task.damping_length * n) + 1.0, 0.0, 1.0)
    thicker = 1.0 + (max(task.reynolds / DAMPING_REYNOLDS, 1.0) - 1.0) * way_in**2
    tau_p = 3.0 * task.wind_speed * n / task.reynolds * thicker + 0.5
    # Magic parameter 3/16: the halfway wall then sits exactly halfway, whatever the viscosity.
    tau_m = 0.5 + (3.0 / 16.0) / (tau_p - 0.5)
    return 1.0 / tau_p, 1.0 / tau_m


def coefficients(
    task: Task,
    shapes: list[Polygon | None],
    n: int = 12,
    walls: str = "curved",
    device: str | None = None,
    offset: Offset = (0.0, 0.0),
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Run all shapes as one batch. Returns the drag and the lift coefficient [step, shape] and, per shape,
    whether the flow stayed stable."""
    if walls not in ("curved", "staircase"):
        raise ValueError("walls must be 'curved' or 'staircase'")
    if not shapes:
        nx = round(task.length * n)
        steps = int(task.flow_throughs * nx / task.wind_speed)
        return np.empty((steps, 0)), np.empty((steps, 0)), np.empty(0, dtype=bool)
    kind, q = map(np.stack, zip(*(lattice(task, shape, n, walls, offset) for shape in shapes), strict=True))
    batch, ny, nx = kind.shape
    u = task.wind_speed
    rate_even, rate_odd = relaxation_rates(task, n)
    # The wind at the inlet, per row: uniform in the open tunnel, a parabola between the walls of a channel.
    y = geometry.cell_centres(task, n, offset)[1]
    wind = 1.5 * u * np.clip(1.0 - (2.0 * y / task.height) ** 2, 0.0, None) if task.channel else np.full(ny, u)
    # Start: that wind everywhere plus a 1 % side wind that varies only along the tunnel. The side wind is
    # divergence-free, so it makes no sound waves, and it starts vortex shedding without random numbers.
    side = 0.01 * u * np.sin(4.0 * math.pi * (np.arange(nx) + 0.5) / nx)
    cu = 3.0 * (geometry.CX[:, None, None] * wind[:, None] + geometry.CY[:, None, None] * side)
    start = np.array(WEIGHTS)[:, None, None] * (cu + 0.5 * cu * cu - 1.5 * (wind[:, None] ** 2 + side * side))
    steps = int(task.flow_throughs * nx / u)
    # Row 0 is the wall of a channel; the open tunnel has no such row.
    wall_row = 0 if task.channel else -1
    # An even block ends in the buffer it started from, so the recorded graph can be replayed as it is.
    block = min(BLOCK, steps + steps % 2)
    with wp.ScopedDevice(device):
        src = wp.array(np.ascontiguousarray(np.broadcast_to(start, (batch, *start.shape))), dtype=Real)
        inlet = wp.array(wind, dtype=Real)
        rates = [wp.array(rate, dtype=Real) for rate in (rate_even, rate_odd)]
        dst = wp.zeros_like(src)
        kind_on_device = wp.array(kind, dtype=wp.uint8)
        wall = wp.array(q, dtype=Real)
        force = wp.zeros((block, batch, 2), dtype=wp.int64)
        unstable = wp.zeros(batch, dtype=wp.int32)
        with wp.ScopedCapture() as capture:
            force.zero_()
            for t in range(block):
                wp.launch(
                    step,
                    dim=kind.shape,
                    inputs=[src, kind_on_device, wall, inlet, *rates, t, wall_row],
                    outputs=[dst, force, unstable],
                )
                src, dst = dst, src
        history = []
        for _ in range(0, steps, block):
            wp.capture_launch(capture.graph)
            # Only the per-step force sums come back to the host. The copy matters on the CPU, where
            # numpy() is a view of the live buffer.
            history.append(force.numpy().copy())
        stable = unstable.numpy() == 0
    # The last block may run past the end; the surplus steps are dropped.
    history = np.concatenate(history)[:steps] * (2.0 / (u * u * n) / 2.0**FORCE_BITS)
    return history[:, :, 0], history[:, :, 1], stable


def window(cl: np.ndarray) -> tuple[float, float, float]:
    """The stretch of a run that is averaged, as two times in steps, and half the swing of the lift there:
    the second half of the run, cut to whole shedding periods when the wake sheds.

    A period begins where the lift crosses its mean upwards. That happens between two steps, and the time
    is read off the straight line between them. With ends on whole steps the mean jumped by a step's worth
    of drag whenever a crossing moved across a step (entry 16 of DECISIONS.md)."""
    half = len(cl) // 2
    start, stop = float(half), float(len(cl) - 1)
    signal = cl[half:] - cl[half:].mean()
    swing = float(signal.max() - signal.min()) / 2.0
    upward = np.nonzero((signal[:-1] < 0) & (signal[1:] >= 0))[0]
    if len(upward) > 3 and swing > 0.01:
        # Whole periods, so the result does not depend on where the run stops.
        start, stop = (float(half + k + signal[k] / (signal[k] - signal[k + 1])) for k in (upward[0], upward[-1]))
    return start, stop, swing


def mean_between(history: np.ndarray, start: float, stop: float) -> float:
    """Mean of a recorded history between two times in steps, along straight lines from step to step."""
    if stop <= start:  # a run of one or two steps has no stretch to average over
        return float(np.interp(start, np.arange(len(history)), history))
    times = np.concatenate(([start], np.arange(math.ceil(start), math.floor(stop) + 1), [stop]))
    return float(np.trapezoid(np.interp(times, np.arange(len(history)), history), times) / (stop - start))


def score(cd: np.ndarray, cl: np.ndarray) -> dict:
    """Mean drag over the second half of a run, over whole shedding periods when the wake sheds."""
    start, stop, swing = window(cl)
    return {"drag": mean_between(cd, start, stop), "lift_mean": mean_between(cl, start, stop), "lift_swing": swing}


def simulate(
    task: Task,
    shapes: list[Polygon | None],
    n: int = 12,
    walls: str = "curved",
    device: str | None = None,
    offset: Offset = (0.0, 0.0),
) -> list[dict]:
    """Score every shape with n cells per cargo diameter; None is the bare cargo. All valid shapes run
    at once as one batch on the device (default: the GPU if there is one). The offset moves the bodies
    against the grid, in cells."""
    errors = [None if shape is None else geometry.check(task, shape) for shape in shapes]
    valid = [shape for shape, error in zip(shapes, errors, strict=True) if error is None]
    results = []
    if valid:
        cd, cl, stable = coefficients(task, valid, n, walls, device, offset)
        for k, shape in enumerate(valid):
            if not stable[k]:
                results.append({"ok": False, "unstable": True, "error": "the flow became unstable for this shape"})
                continue
            results.append({"ok": True, **score(cd[:, k], cl[:, k]), "area": geometry.body_area(task, shape),
                            "length": geometry.body_length(task, shape), "n": n, "walls": walls})
    results = iter(results)
    return [{"ok": False, "error": error} if error else next(results) for error in errors]
