# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Fast checks of the referee: a small tunnel and a few hundred steps."""
import math
import sys
from dataclasses import replace

import numpy as np
import pytest
import warp as wp

from tunnel_taught import geometry, judge
from tunnel_taught.geometry import CX, CY, OPP
from tunnel_taught.tunnel import (
    SOLID,
    WEIGHTS,
    Real,
    Task,
    coefficients,
    lattice,
    mean_between,
    relaxation_rates,
    score,
    simulate,
    window,
)

SMALL = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.4)
N = 8
KITE = [[-1.0, 0.1], [0.1, 0.45], [2.0, 0.0], [0.1, -0.45]]
WEDGE = [[-0.9, -0.3], [1.5, -0.5], [1.5, 0.6]]
DEVICES = ["cpu"] + (["cuda:0"] if wp.is_cuda_available() else [])


def numpy_step(f, fpost, walls, u, om_p, om_m):
    """The staircase scheme written the long way: full populations, double precision, collide then stream.
    Arrays are [direction, column, row]; walls[d] is where the link in direction d ends at a wall; the
    rates are one number or one per column. Returns the force on the body."""
    rho = f.sum(axis=0)
    ux = np.tensordot(CX, f, 1) / rho
    uy = np.tensordot(CY, f, 1) / rho
    usq = 1.5 * (ux * ux + uy * uy)
    for a in range(9):
        cu = 3.0 * (CX[a] * ux + CY[a] * uy)
        even = 0.5 * (f[a] + f[OPP[a]]) - WEIGHTS[a] * rho * (1.0 + 0.5 * cu * cu - usq)
        odd = 0.5 * (f[a] - f[OPP[a]]) - WEIGHTS[a] * rho * cu
        fpost[a] = f[a] - om_p * even - om_m * odd
    fx = fy = 0.0
    for k in range(1, 9):
        from_wall = walls[OPP[k]]
        back = fpost[OPP[k]]
        f[k] = np.where(from_wall, back, np.roll(fpost[k], (CX[k], CY[k]), axis=(0, 1)))
        fx += 2.0 * CX[OPP[k]] * back[from_wall].sum()
        fy += 2.0 * CY[OPP[k]] * back[from_wall].sum()
    f[0] = fpost[0]
    sideways = 0.5 * (f[2] - f[4])
    rho_in = (f[0, 0] + f[2, 0] + f[4, 0] + 2.0 * (f[3, 0] + f[6, 0] + f[7, 0])) / (1.0 - u)
    f[1, 0] = f[3, 0] + 2.0 / 3.0 * rho_in * u
    f[5, 0] = f[7, 0] - sideways[0] + rho_in * u / 6.0
    f[8, 0] = f[6, 0] + sideways[0] + rho_in * u / 6.0
    u_out = f[0, -1] + f[2, -1] + f[4, -1] + 2.0 * (f[1, -1] + f[5, -1] + f[8, -1]) - 1.0
    f[3, -1] = f[1, -1] - 2.0 / 3.0 * u_out
    f[7, -1] = f[5, -1] + sideways[-1] - u_out / 6.0
    f[6, -1] = f[8, -1] - sideways[-1] - u_out / 6.0
    return fx, fy


@pytest.fixture(params=["numpy", "numba"])
def reference_step(request):
    if request.param == "numpy":
        return numpy_step
    folder = request.config.getoption("--core-dir")
    if folder is None:
        pytest.skip("pass --core-dir=FOLDER to compare against the numba reference solver core.py")
    pytest.importorskip("numba")
    sys.path.insert(0, folder)
    return pytest.importorskip("core").step


@pytest.mark.parametrize("device", DEVICES)
def test_staircase_matches_reference(reference_step, device):
    # The outside reference knows solid cells and one viscosity only. It gets the bare cargo, a body with no
    # wall thinner than a cell, in a tunnel without the damping stretch. The reference above takes the links
    # and a rate per column, and gets the kite, whose tips are thinner than a cell, in the tunnel as it is.
    own = reference_step is numpy_step
    shape, task = (KITE, SMALL) if own else (None, replace(SMALL, damping_length=0.0))
    kind, q = lattice(task, shape, N, "staircase", (0.0, 0.0))
    solid = np.ascontiguousarray((kind == SOLID).T)
    walls = np.concatenate([np.zeros((1, *solid.shape), dtype=bool), (q > 0.0).transpose(0, 2, 1)])
    nx, ny = solid.shape
    u = task.wind_speed
    rates = relaxation_rates(task, N)
    assert (rates[0][-1] < rates[0][0]) == own  # thicker air at the outlet, where there is a damping stretch
    rates = [rate[:, None] for rate in rates] if own else [float(rate[0]) for rate in rates]
    side = np.tile(0.01 * u * np.sin(4.0 * math.pi * (np.arange(nx) + 0.5) / nx)[:, None], (1, ny))
    f = np.empty((9, nx, ny))
    for k in range(9):
        cu = 3.0 * (CX[k] * u + CY[k] * side)
        f[k] = WEIGHTS[k] * (1.0 + cu + 0.5 * cu * cu - 1.5 * (u * u + side * side))
    fpost = f.copy()

    cd, cl, stable = coefficients(task, [shape], N, "staircase", device)
    mask = walls if own else solid
    expected = np.array([reference_step(f, fpost, mask, u, *rates) for _ in cd]) * 2.0 / (u * u * N)

    assert stable.all() and len(cd) == int(task.flow_throughs * nx / u)
    # Single precision limits the agreement; with TUNNEL_TAUGHT_DOUBLE=1 the same check holds to 1e-7.
    tolerance = 1e-7 if Real is wp.float64 else 1e-4
    np.testing.assert_allclose(cd[:, 0], expected[:, 0], rtol=0.0, atol=tolerance)
    np.testing.assert_allclose(cl[:, 0], expected[:, 1], rtol=0.0, atol=tolerance)


def test_wall_distance_on_a_circle():
    task, n = Task(), 12
    solid = geometry.rasterise(task, None, n)
    q = geometry.wall_distances(task, None, n, solid)
    x, y = geometry.cell_centres(task, n)
    for d in range(1, 9):
        assert np.array_equal(q[d - 1] > 0.0, ~solid & geometry.neighbour(solid, d))
        rows, cols = np.nonzero(q[d - 1])
        # Distance from the cell centre to the circle along the unit direction of the link, as a fraction of the link.
        reach = math.hypot(CX[d], CY[d])
        b = (x[cols] * CX[d] + y[rows] * CY[d]) / reach
        expected = (-b - np.sqrt(b * b - (x[cols] ** 2 + y[rows] ** 2 - 0.25))) * n / reach
        assert np.all(expected > 0.0) and np.all(expected <= 1.0)
        np.testing.assert_allclose(q[d - 1, rows, cols], expected, rtol=0.0, atol=1e-6)


def test_wall_distance_on_straight_edges():
    # Walls at 0.72 lie 0.3 of a cell beyond the centres at 0.75 when a cell is 0.1 wide; a diagonal link
    # crosses a straight wall at the same fraction, and the corner links pass exactly through a vertex.
    task, n = Task(), 10
    box = [[-0.72, -0.72], [0.72, -0.72], [0.72, 0.72], [-0.72, 0.72]]
    q = geometry.wall_distances(task, box, n, geometry.rasterise(task, box, n))
    # Four walls, three directions, 14 cells; corner links counted once. At each corner one diagonal link
    # between two fluid cells clips the box, and it is cut for both of them.
    assert (q > 0.0).sum() == 4 * 3 * 14 - 4 + 4 * 2
    np.testing.assert_allclose(q[q > 0.0], 0.3, rtol=0.0, atol=1e-9)


@pytest.mark.parametrize("offset", judge.POSITIONS)
def test_a_tail_thinner_than_a_cell_is_a_wall_at_every_grid_position(offset):
    # A needle behind the cargo, 0.02 thick at its root: no cell of a grid of 12 fits into it.
    task, n = Task(), 12
    needle = [[0.6, 0.01], [3.0, 0.0], [0.6, -0.01]]
    solid = geometry.rasterise(task, needle, n, offset)
    q = geometry.wall_distances(task, needle, n, solid, offset)
    x, y = geometry.cell_centres(task, n, offset)
    below, above = np.nonzero(y < -0.01)[0][-1], np.nonzero(y > 0.01)[0][0]
    for column in np.nonzero((x > 0.65) & (x < 2.95))[0]:
        # From the last row below the needle to the first row above it, straight up: a solid cell or a
        # link that is cut for both of its cells.
        open_path = all(
            not solid[row, column] and not solid[row + 1, column] and q[1, row, column] == 0.0
            and q[3, row + 1, column] == 0.0 for row in range(below, above))
        assert not open_path
    for d in range(1, 9):
        between_fluid = ~solid & geometry.neighbour(~solid, d)
        there = geometry.neighbour(q[OPP[d] - 1] > 0.0, d)
        assert np.array_equal((q[d - 1] > 0.0) & between_fluid, there & between_fluid)


def test_a_cell_centre_on_the_outline_is_not_walled_in():
    # With the body moved half a cell, cell centres lie on the centreline, and one of them on the tip of
    # this tail. Links that only touch the outline there stay open: the cell at the tip belongs to the flow.
    task, n, offset = Task(), 12, (0.5, 0.5)
    tail = [[0.0, 0.45], [3.0, 0.0], [0.0, -0.45]]
    solid = geometry.rasterise(task, tail, n, offset)
    q = geometry.wall_distances(task, tail, n, solid, offset)
    x, y = geometry.cell_centres(task, n, offset)
    row, column = np.argmin(np.abs(y)), np.argmin(np.abs(x - 3.0))
    assert (x[column], y[row]) == (3.0, 0.0) and not solid[row, column]
    assert np.nonzero(q[:, row, column])[0].tolist() == [2]  # only the link west, direction 3, ends in the body
    assert ((q > 0.0).sum(axis=0) < 7).all()


# A plate walked out and back in 31 steps of 0.0009, as the review of the rule's first version drew it.
STEPS = [[1.0 + 0.0009 * step, 0.0] for step in range(32)]
SHORT_STEPS = STEPS + STEPS[-2:0:-1]


@pytest.mark.parametrize("points", [
    [[1.0, 0.0], [3.0, 0.0], [2.0, 0.0]],  # the plate of issue 19: three points on one line
    [[0.5, 0.5], [2.0, 0.0], [3.0, 0.0], [2.0, 0.0], [0.5, -0.5]],  # a body with a spike, out and back
    [[1.0, 0.0], [3.0, 0.0], [3.0, 5e-10], [1.0, 5e-10]],  # a sliver thinner than a billionth
    [[-3.0, 0.0], [0.0, 0.5], [5.0, 0.0], [0.0, 0.5]],  # a line walked out and back
    SHORT_STEPS,  # a plate of 0.028, no two edges of which share more than ALONG
    # Two spikes of 0.0006: each is under ALONG, and together they are over it.
    [[0.5, 0.5], [2.0, 0.0], [2.0006, 0.0], [2.0, 0.0], [0.5, -0.5], [0.0, 0.0], [-0.0006, 0.0], [0.0, 0.0]],
])
def test_an_outline_whose_edges_lie_on_each_other_is_refused_before_the_tunnel(points):
    assert "needs a thickness" in geometry.check(Task(), points)
    result = simulate(SMALL, [points], N, device="cpu")[0]
    assert not result["ok"] and "unstable" not in result and "needs a thickness" in result["error"]


@pytest.mark.parametrize("points", [
    [[1.0, 0.001], [3.0, 0.0], [1.0, -0.001]],  # a tail whose tip is a thousandth of a radian wide
    [[1.0, 0.0], [3.0, 0.0], [3.0, 1e-8], [1.0, 1e-8]],  # a sliver of a hundred-millionth
    [[0.5, 0.5], [0.5, 0.5], [2.0, 0.0], [0.5, -0.5]],  # a point given twice
    [[0.5, 0.5], [1.25, 0.25], [2.0, 0.0], [0.5, -0.5]],  # a corner in the middle of a straight side
    [[0.5, 0.5], [2.0, -0.5], [2.0, 0.5], [0.5, -0.5]],  # a bow tie: two edges cross, none lies on another
    [[0.5, 0.5], [2.0, 0.0], [2.0005, 0.0], [2.0, 0.0], [0.5, -0.5]],  # a spike shorter than ALONG
])
def test_thin_sharp_and_crossing_outlines_are_allowed(points):
    assert geometry.check(Task(), points) is None


@pytest.mark.parametrize("offset", judge.POSITIONS)
def test_the_thinnest_plate_the_rules_allow_is_a_wall_at_every_official_position(offset):
    # The plate of issue 19 with a thickness of a hundred-millionth. Without a thickness it was a wall at
    # three positions (about 290 link ends) and nothing at (0.5, 0.5), where a row of cell centres lies on it.
    task, n = Task(), judge.OFFICIAL_CELLS
    plate = [[1.0, 0.0], [3.0, 0.0], [3.0, 1e-8], [1.0, 1e-8]]
    assert geometry.check(task, plate) is None
    bare = geometry.wall_distances(task, None, n, geometry.rasterise(task, None, n, offset), offset)
    walls = geometry.wall_distances(task, plate, n, geometry.rasterise(task, plate, n, offset), offset)
    assert 280 <= int((walls > 0.0).sum() - (bare > 0.0).sum()) <= 300


@pytest.mark.parametrize("device", DEVICES)
@pytest.mark.parametrize("walls", ["curved", "staircase"])
def test_batch_equals_single_runs(device, walls):
    shapes = [None, KITE, WEDGE]
    together = simulate(SMALL, shapes, N, walls, device)
    alone = [simulate(SMALL, [shape], N, walls, device)[0] for shape in shapes]
    assert all(result["ok"] for result in together)
    assert together == alone


def test_a_shedding_wake_is_averaged_over_whole_periods():
    step = np.arange(4000)
    lift = 0.2 * np.sin(2.0 * np.pi * (step + 0.5) / 100.0)
    start, stop, swing = window(lift)
    # The lift crosses its mean upwards halfway between steps 99 and 100 of every period of 100 steps.
    assert (start, stop) == pytest.approx((2099.5, 3899.5), abs=1e-6)
    assert swing == pytest.approx(0.2, rel=1e-3)


def test_a_steady_wake_is_averaged_over_the_whole_second_half():
    assert window(np.full(4000, 0.3))[:2] == (2000.0, 3999.0)


def test_the_mean_between_two_times_follows_straight_lines_between_the_steps():
    ramp = np.arange(10.0)
    assert mean_between(ramp, 2.5, 7.25) == pytest.approx(0.5 * (2.5 + 7.25))
    assert mean_between(ramp**2, 3.0, 5.0) == pytest.approx((0.5 * (9 + 16) + 0.5 * (16 + 25)) / 2.0)


def test_a_run_of_one_or_two_steps_has_its_last_value_for_a_mean():
    for history in (np.array([0.7]), np.array([0.2, 0.7])):
        start, stop, swing = window(history)
        assert mean_between(history, start, stop) == pytest.approx(0.7) and swing == 0.0


def test_the_score_does_not_jump_when_a_crossing_moves_across_a_step():
    # The upward crossings of the lift lie a hair before steps 2050, 2150, ... in one run and a hair after
    # them in the other. The drag rises by 0.001 a step, so a window that ends on whole steps would move
    # the mean by 0.001 between the two runs.
    step = np.arange(4000)
    drag = step / 1000.0
    scores = [score(drag, 0.2 * np.sin(2.0 * np.pi * (step - 50 - shift) / 100.0))["drag"] for shift in (-1e-7, 1e-7)]
    assert scores[0] == pytest.approx(3.0, abs=1e-6)
    assert scores[1] == pytest.approx(scores[0], abs=1e-8)


def test_invalid_shape_is_reported_and_not_run():
    outside = [[0.0, 0.0], [SMALL.x_max + 1.0, 0.0], [0.0, 1.0]]
    results = simulate(SMALL, [outside, None, [[0.0, 0.0], [1.0, 0.0]]], N, device="cpu")
    assert [result["ok"] for result in results] == [False, True, False]
    assert "inside" in results[0]["error"] and "points" in results[2]["error"]
    assert results[1] == simulate(SMALL, [None], N, device="cpu")[0]


def test_the_air_thickens_only_before_the_outlet_and_alike_on_both_grids():
    task = Task()
    coarse, fine = (1.0 / relaxation_rates(task, n)[0] - 0.5 for n in (12, 24))  # three times the viscosity
    # Up to three diameters before the outlet the viscosity is the task's own.
    assert len(coarse) == 240 and np.all(coarse[:204] == coarse[0])
    assert coarse[0] == pytest.approx(3.0 * 0.06 * 12 / 100.0, rel=1e-12)
    assert np.all(np.diff(coarse[204:]) > 0.0)
    # At the outlet the Reynolds number has fallen from 100 to 4, less the half cell to the edge.
    assert 0.95 < coarse[-1] / coarse[0] / 25.0 < 1.0
    # The stretch is a part of the tunnel, not of the grid: twice the cells, the same air at the same place.
    np.testing.assert_allclose(fine.reshape(-1, 2).mean(axis=1) / 2.0, coarse, rtol=2e-3)
    even, odd = relaxation_rates(task, 12)
    np.testing.assert_allclose((1.0 / even - 0.5) * (1.0 / odd - 0.5), 3.0 / 16.0)
    assert len(set(relaxation_rates(replace(task, damping_length=0.0), 12)[0])) == 1


def test_a_body_two_diameters_tall_gets_a_drag_with_the_damping_stretch_and_none_without():
    # The outline of issue 14, on a grid half as fine as the practice judge's and for a quarter of its run.
    # Without the stretch the run fails within two flow-throughs; where it fails is entry 16 of DECISIONS.md.
    tall = [[-2.0, 0.0], [-0.5, 0.6], [0.0, 1.0], [0.5, 0.6], [3.0, 0.0], [0.5, -0.6], [0.0, -1.0], [-0.5, -0.6]]
    short = Task(flow_throughs=2.0)
    plain, damped = (simulate(replace(short, damping_length=length), [tall], 6, "staircase", "cpu")[0]
                     for length in (0.0, short.damping_length))
    assert plain == {"ok": False, "unstable": True, "error": "the flow became unstable for this shape"}
    assert damped["ok"] and 2.0 < damped["drag"] < 3.5


def test_unstable_flow_is_reported():
    storm = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=4.0, wind_speed=0.4, reynolds=1e6)
    result = simulate(storm, [None], N, device="cpu")[0]
    assert result == {"ok": False, "unstable": True, "error": "the flow became unstable for this shape"}


def test_a_whole_cell_across_the_wind_changes_nothing():
    # Top and bottom are periodic, so moving the body by one cell across the wind is the same flow.
    base, moved = (simulate(SMALL, [KITE, None], N, device="cpu", offset=offset) for offset in ((0.0, 0.0), (0.0, 1.0)))
    assert [r["drag"] for r in base] == [r["drag"] for r in moved]


def test_a_part_of_a_cell_changes_the_score_only_a_little():
    # At Reynolds 40 the wake is steady, so after two flow-throughs the drag has settled and what is left
    # between two grid positions is the grid: 7 % at 8 cells a diameter. The short run of SMALL is still
    # starting up, and its mean differs by a factor of two between positions.
    settled = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=2.0, reynolds=40.0)
    base, moved = (simulate(settled, [KITE], N, device="cpu", offset=offset)[0] for offset in ((0.0, 0.0), (0.5, 0.5)))
    assert base["drag"] != moved["drag"] and abs(moved["drag"] / base["drag"] - 1.0) < 0.1


def test_channel_adds_one_wall_row():
    channel = Task(length=8.0, height=4.0, inlet_distance=2.0, channel=True)
    solid = geometry.rasterise(channel, None, N)
    y = geometry.cell_centres(channel, N)[1]
    assert solid.shape == (4 * N + 1, 8 * N) and solid[0].all() and not solid[1:, 0].any()
    assert math.isclose(y[1], -2.0 + 0.5 / N) and math.isclose(y[-1], 2.0 - 0.5 / N)


def test_channel_walls_raise_the_drag_and_are_not_counted_in_it():
    # Between solid walls the cylinder blocks a larger share of the stream, and the parabolic inlet is
    # fastest in the middle, where the cylinder sits: the drag has to be higher than in the open tunnel.
    size = {"length": 8.0, "height": 4.0, "inlet_distance": 2.0, "flow_throughs": 0.4}
    free, walled = (simulate(Task(channel=channel, **size), [None], N, device="cpu")[0] for channel in (False, True))
    assert free["ok"] and walled["ok"] and walled["drag"] > 1.2 * free["drag"]
    # The friction on the channel walls is not part of the score: an empty channel has no drag at all.
    cd, cl, stable = coefficients(Task(channel=True, cargos=(), **size), [None], N, device="cpu")
    assert stable.all() and not cd.any() and not cl.any()


def test_empty_batch_and_package_version():
    import tunnel_taught

    assert tunnel_taught.__version__ == "1.0.0"
    cd, cl, stable = coefficients(SMALL, [], N, device="cpu")
    assert cd.shape[1] == 0 and cl.shape[1] == 0 and stable.size == 0
    assert simulate(SMALL, [], N, device="cpu") == []
