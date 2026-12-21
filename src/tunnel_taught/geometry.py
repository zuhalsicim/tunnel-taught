# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Shapes on the lattice: validity checks, the solid mask and the wall position along every boundary link."""
from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from .tasks import Task

Polygon = list[list[float]]
Offset = tuple[float, float]

# D2Q9 link directions: rest, four along the axes, four diagonal. OPP[d] points against d.
CX = np.array([0, 1, 0, -1, 0, 1, -1, -1, 1])
CY = np.array([0, 0, 1, 0, -1, 1, 1, -1, -1])
OPP = np.array([0, 3, 4, 1, 2, 7, 8, 5, 6])

# A wall distance of exactly zero would read as "no wall" in the dense array, so hits are kept just above it.
Q_MIN = 1e-6
# Slack on the edge parameter, so a link through a shared vertex is not lost to rounding between two edges.
EDGE_SLACK = 1e-9
# Spacing of the sample points that measure the area of a body, in cargo diameters.
AREA_STEP = 0.01
# An outline lies on itself where two of its edges run closer than CLOSE to each other, and it may do so over
# ALONG in all, both in cargo diameters. CLOSE is far below anything a designer writes on purpose and far
# above EDGE_SLACK on every grid in use. Two edges that meet in a corner are that close next to the corner,
# over CLOSE divided by the sine of the angle; ALONG lets an outline pass whose 64 corners are each a
# ten-thousandth of a radian wide.
CLOSE = 1e-9
ALONG = 1e-3


def is_point(value: object) -> bool:
    """A list of two numbers that a float can hold. A truth value is not a number here, although Python
    counts it as an integer. The comparison turns away NaN, the infinities and integers of hundreds of
    digits without converting anything, so nothing can overflow."""
    return isinstance(value, list) and len(value) == 2 and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= sys.float_info.max for v in value)


def check(task: Task, points: object) -> str | None:
    """Return an error text, or None if the polygon is allowed in this task."""
    if not isinstance(points, list) or not 3 <= len(points) <= task.max_vertices:
        return f"give 3 to {task.max_vertices} points"
    for p in points:
        if not is_point(p):
            return "each point must be [x, y] with finite numbers"
        if not (task.x_min <= p[0] <= task.x_max and abs(p[1]) <= task.y_max):
            return f"points must stay inside x {task.x_min}..{task.x_max}, y -{task.y_max}..{task.y_max}"
    pair = edges_on_each_other(points)
    if pair is not None:
        return (f"the edge that starts at point {pair[0] + 1} lies on the edge that starts at point {pair[1] + 1}; "
                "every part of the body needs a thickness")
    if task.max_length is not None and body_length(task, points) > task.max_length:
        return f"the body is {body_length(task, points):.4g} long, the limit is {task.max_length:g}"
    if task.max_area is not None and body_area(task, points) > task.max_area:
        return f"the body has area {body_area(task, points):.4g}, the limit is {task.max_area:g}"
    return None


def edges_on_each_other(points: Polygon) -> tuple[int, int] | None:
    """Two edges that lie on each other, each named by the point it starts at; None for an outline that
    lies on itself over no more than ALONG in all.

    Where two edges coincide the body has no thickness: the even-odd rule finds no inside on either side.
    A grid whose cell centres lie on that line cannot see such a plate, because a crossing at the end of a
    link cuts nothing, and a grid beside it can (entry 16 of DECISIONS.md). So the outline is turned away
    before it reaches a grid.

    The length is added up over all pairs of edges. A plate walked out and back in steps that are each
    shorter than ALONG is then refused like one walked in a single step. The pair that is named is the
    first that is over ALONG by itself, and where no pair is, the one with the longest stretch in common."""
    a = np.asarray(points, dtype=float)
    edge = np.roll(a, -1, axis=0) - a
    length = np.hypot(edge[:, 0], edge[:, 1])
    # An edge without length divides by zero and is NaN from then on, which no comparison below finds true.
    # An edge that leaves the ruler's line by less than about 1e-300 over its length overflows the division
    # further down. Both quotients are then infinite, and the clip makes of them what is right: the whole
    # edge if it starts within CLOSE of the line, nothing of it otherwise.
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        # Edge i is the ruler. For both ends of every edge j: how far along the ruler, and how far off it.
        ux, uy = (edge[:, 0] / length)[:, None], (edge[:, 1] / length)[:, None]
        along, off = [], []
        for end in (a, np.roll(a, -1, axis=0)):
            wx, wy = end[None, :, 0] - a[:, None, 0], end[None, :, 1] - a[:, None, 1]
            along.append(wx * ux + wy * uy)
            off.append(wx * uy - wy * ux)
        # The part of edge j, as fractions of it, that is no further than CLOSE from the ruler's line.
        turn = off[1] - off[0]
        enter, leave = (-CLOSE - off[0]) / turn, (CLOSE - off[0]) / turn
        first = np.where(turn == 0.0, 0.0, np.clip(np.minimum(enter, leave), 0.0, 1.0))
        last = np.where(turn == 0.0, np.where(np.abs(off[0]) <= CLOSE, 1.0, 0.0),
                        np.clip(np.maximum(enter, leave), 0.0, 1.0))
        # How much of the ruler that part covers.
        ends = [along[0] + part * (along[1] - along[0]) for part in (first, last)]
        shared = np.minimum(np.maximum(*ends), length[:, None]) - np.maximum(np.minimum(*ends), 0.0)
    np.fill_diagonal(shared, 0.0)
    # Two edges with nothing in common come out negative, and an edge without length as NaN.
    shared = np.where(shared > 0.0, shared, 0.0)
    # Every pair is in the sum twice, once with each of its edges as the ruler.
    if 0.5 * shared.sum() <= ALONG:
        return None
    alone = np.argwhere(shared > ALONG)
    first = alone[0] if len(alone) else np.unravel_index(np.argmax(shared), shared.shape)
    return int(first[0]), int(first[1])


def cell_centres(task: Task, n: int, offset: Offset = (0.0, 0.0)) -> tuple[np.ndarray, np.ndarray]:
    """Coordinates of the cell centres along the tunnel and across it, with n cells per cargo diameter.
    The offset moves the body against the grid, in cells along and across the wind."""
    # A channel has one extra row, row 0, which is the wall: across the periodic edge it closes the
    # bottom and the top. The fluid rows then span exactly the height of the task.
    wall_rows = 1 if task.channel else 0
    nx, ny = round(task.length * n), round(task.height * n) + wall_rows
    x = (np.arange(nx) + 0.5 - offset[0]) / n - task.inlet_distance
    return x, (np.arange(ny) + 0.5 - wall_rows - offset[1]) / n - 0.5 * task.height


def rasterise(task: Task, points: Polygon | None, n: int, offset: Offset = (0.0, 0.0)) -> np.ndarray:
    """Solid mask [row, column]: a cell is solid when its centre lies in the polygon or in a cargo circle."""
    solid = inside(task, points, *np.meshgrid(*cell_centres(task, n, offset)))
    if task.channel:
        solid[0, :] = True
    return solid


def inside(task: Task, points: Polygon | None, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """Which of the given positions lie in the body: in the polygon or in a cargo circle."""
    solid = np.zeros(px.shape, dtype=bool)
    if points is not None:
        # Even-odd rule: a centre is inside when a ray to the right crosses an odd number of edges.
        # An edge that rises by less than about 1e-306 overflows the division for positions far above or
        # below it. Those fail the first test anyway. Between the two ends of an edge the quotient is at
        # most as large as the edge is long.
        with np.errstate(over="ignore"):
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1], strict=True):
                if y1 != y2:
                    solid ^= ((y1 > py) != (y2 > py)) & (px < x1 + (py - y1) * (x2 - x1) / (y2 - y1))
    for cx, cy, diameter in task.cargos:
        solid |= (px - cx) ** 2 + (py - cy) ** 2 < 0.25 * diameter * diameter
    return solid


def neighbour(mask: np.ndarray, d: int) -> np.ndarray:
    """The mask one link in direction d away: periodic across the tunnel, False beyond the inlet and the outlet."""
    out = np.roll(mask, (-CY[d], -CX[d]), axis=(0, 1))
    if CX[d] == 1:
        out[:, -1] = False
    if CX[d] == -1:
        out[:, 0] = False
    return out


def crossings(
    px: np.ndarray, py: np.ndarray, dx: float, dy: float, ax: np.ndarray, ay: np.ndarray, ex: np.ndarray, ey: np.ndarray
) -> np.ndarray:
    """t[link, edge]: where the link p + t d crosses the edge a + s e, as a fraction of the link, solved with
    cross products for all links and edges at once; infinite where they do not cross."""
    # A link parallel to an edge divides by zero, one that is parallel to within about 1e-306 overflows.
    # Both end as "no crossing with this edge".
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        wx, wy = ax - px[:, None], ay - py[:, None]
        den = dx * ey - dy * ex
        t = (wx * ey - wy * ex) / den
        s = (wx * dy - wy * dx) / den
        on_both = (t >= -EDGE_SLACK) & (t <= 1.0 + EDGE_SLACK) & (s >= -EDGE_SLACK) & (s <= 1.0 + EDGE_SLACK)
    return np.where(on_both, t, np.inf)


def wall_distances(
    task: Task, points: Polygon | None, n: int, solid: np.ndarray, offset: Offset = (0.0, 0.0)
) -> np.ndarray:
    """q[d - 1, row, column]: the fraction of the link from a fluid cell in direction d that lies in front of
    the wall, in (0, 1]; 0 where the link is free. The wall is the true outline, not the staircase.

    A link between two fluid cells that crosses the outline is cut by it as well. So a part of the body that
    is thinner than a cell is a thin plate at every grid position, and not a gap wherever no cell centre
    happens to lie in it (entry 16 of DECISIONS.md)."""
    x, y = cell_centres(task, n, offset)
    corners = np.asarray(points, dtype=float) if points is not None else np.empty((0, 2))
    ax, ay = corners[:, 0], corners[:, 1]
    ex, ey = np.roll(ax, -1) - ax, np.roll(ay, -1) - ay
    fluid = ~solid
    q = np.zeros((8, *solid.shape))
    for d in range(1, 9):
        rows, cols = np.nonzero(fluid & neighbour(solid, d))
        px, py, dx, dy = x[cols], y[rows], CX[d] / n, CY[d] / n
        # A fluid centre lies outside every part of the body, so the nearest crossing of any outline is the wall.
        hit = crossings(px, py, dx, dy, ax, ay, ex, ey).min(axis=1, initial=np.inf)
        with np.errstate(divide="ignore", invalid="ignore"):
            for cx, cy, diameter in task.cargos:
                ox, oy = px - cx, py - cy
                b = ox * dx + oy * dy
                c = ox * ox + oy * oy - 0.25 * diameter * diameter
                disc = b * b - (dx * dx + dy * dy) * c
                # Entry root of the quadratic in the form that does not subtract nearly equal numbers.
                t = c / (np.sqrt(np.maximum(disc, 0.0)) - b)
                hit = np.where((disc >= 0.0) & (t >= 0.0) & (t <= 1.0), np.minimum(hit, t), hit)
        # A link that finds no crossing gets the halfway wall: it grazed the outline within rounding, or it
        # ends in the wall row of a channel, where halfway is exact.
        q[d - 1, rows, cols] = np.where(np.isfinite(hit), np.clip(hit, Q_MIN, 1.0), 0.5)
    if len(corners):
        # Only a link that starts within one cell of the outline's box can cross the outline. The cargo
        # circles are not tested. On the first task no link between two fluid cells passes through the
        # cargo at any grid position the judges use. On a drawn task such a link can graze a circle, at most
        # 0.11 of a cell deep at 12 cells and 0.05 at 24 (scripts/cargo_links.py, entry 16 of DECISIONS.md).
        near = np.zeros(solid.shape, dtype=bool)
        near[np.ix_((y >= ay.min() - 1.0 / n) & (y <= ay.max() + 1.0 / n),
                    (x >= ax.min() - 1.0 / n) & (x <= ax.max() + 1.0 / n))] = True
        # One direction of each opposite pair: a link is cut for both of its cells or for neither. The
        # first crossing is the wall for the cell the link starts at, the last one for the cell it ends at.
        for d in (1, 2, 5, 6):
            rows, cols = np.nonzero(fluid & near & neighbour(fluid, d))
            t = crossings(x[cols], y[rows], CX[d] / n, CY[d] / n, ax, ay, ex, ey)
            # A crossing at an end of the link is a cell centre that lies on the outline. It cuts nothing:
            # counted, it would wall that cell in on every side, and a single cell shut off from the flow
            # pushes on the body with whatever momentum it started with.
            t[(t <= EDGE_SLACK) | (t >= 1.0 - EDGE_SLACK)] = np.inf
            cut = np.isfinite(t).any(axis=1)
            rows, cols, t = rows[cut], cols[cut], t[cut]
            q[d - 1, rows, cols] = np.clip(t.min(axis=1), Q_MIN, 1.0)
            last = np.where(np.isfinite(t), t, -np.inf).max(axis=1)
            q[OPP[d] - 1, (rows + CY[d]) % solid.shape[0], cols + CX[d]] = np.clip(1.0 - last, Q_MIN, 1.0)
    return q


def body_length(task: Task, points: Polygon | None) -> float:
    """Extent of polygon and cargo together along the wind."""
    xs = [p[0] for p in points or []]
    front = min(xs + [cx - 0.5 * diameter for cx, _, diameter in task.cargos])
    back = max(xs + [cx + 0.5 * diameter for cx, _, diameter in task.cargos])
    return back - front


def body_area(task: Task, points: Polygon | None) -> float:
    """Area of polygon and cargo together, overlaps counted once. Measured on a fixed fine grid of sample
    points, so the area of a body does not depend on the grid the flow is computed on."""
    xs = [p[0] for p in points or []] + [cx + s * 0.5 * d for cx, _, d in task.cargos for s in (-1.0, 1.0)]
    ys = [p[1] for p in points or []] + [cy + s * 0.5 * d for _, cy, d in task.cargos for s in (-1.0, 1.0)]
    px = np.arange(min(xs), max(xs), AREA_STEP) + 0.5 * AREA_STEP
    py = np.arange(min(ys), max(ys), AREA_STEP) + 0.5 * AREA_STEP
    return float(inside(task, points, *np.meshgrid(px, py)).sum()) * AREA_STEP * AREA_STEP
