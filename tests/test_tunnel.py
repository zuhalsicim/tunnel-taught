"""Fast checks of the referee: a small tunnel and a few hundred steps."""
import math
import sys

import numpy as np
import pytest
import warp as wp

from tunnel_taught import geometry
from tunnel_taught.geometry import CX, CY, OPP
from tunnel_taught.tunnel import WEIGHTS, Real, Task, coefficients, simulate, window

SMALL = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.4)
N = 8
KITE = [[-1.0, 0.1], [0.1, 0.45], [2.0, 0.0], [0.1, -0.45]]
WEDGE = [[-0.9, -0.3], [1.5, -0.5], [1.5, 0.6]]
DEVICES = ["cpu"] + (["cuda:0"] if wp.is_cuda_available() else [])


def numpy_step(f, fpost, solid, u, om_p, om_m):
    """The staircase scheme written the long way: full populations, double precision, collide then stream.
    Arrays are [direction, column, row]. Returns the force on the body."""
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
        shift = (CX[k], CY[k])
        from_wall = np.roll(solid, shift, axis=(0, 1))
        from_wall[0 if CX[k] == 1 else -1, :] &= CX[k] == 0
        back = fpost[OPP[k]]
        f[k] = np.where(from_wall, back, np.roll(fpost[k], shift, axis=(0, 1)))
        fx += 2.0 * CX[OPP[k]] * back[from_wall & ~solid].sum()
        fy += 2.0 * CY[OPP[k]] * back[from_wall & ~solid].sum()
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
    solid = np.ascontiguousarray(geometry.rasterise(SMALL, KITE, N).T)
    nx, ny = solid.shape
    u = SMALL.wind_speed
    tau_p = 3.0 * u * N / SMALL.reynolds + 0.5
    tau_m = 0.5 + (3.0 / 16.0) / (tau_p - 0.5)
    side = np.tile(0.01 * u * np.sin(4.0 * math.pi * (np.arange(nx) + 0.5) / nx)[:, None], (1, ny))
    f = np.empty((9, nx, ny))
    for k in range(9):
        cu = 3.0 * (CX[k] * u + CY[k] * side)
        f[k] = WEIGHTS[k] * (1.0 + cu + 0.5 * cu * cu - 1.5 * (u * u + side * side))
    fpost = f.copy()

    cd, cl, stable = coefficients(SMALL, [KITE], N, "staircase", device)
    expected = np.array([reference_step(f, fpost, solid, u, 1.0 / tau_p, 1.0 / tau_m) for _ in cd]) * 2.0 / (u * u * N)

    assert stable.all() and len(cd) == int(SMALL.flow_throughs * nx / u)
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
    assert (q > 0.0).sum() == 4 * 3 * 14 - 4  # four walls, three directions, 14 cells; corner links counted once
    np.testing.assert_allclose(q[q > 0.0], 0.3, rtol=0.0, atol=1e-9)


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
    # The lift crosses its mean upwards between steps 99 and 100 of every period of 100 steps.
    assert (start, stop) == (2099, 3899)
    assert swing == pytest.approx(0.2, rel=1e-3)


def test_a_steady_wake_is_averaged_over_the_whole_second_half():
    assert window(np.full(4000, 0.3))[:2] == (2000, 4000)


def test_invalid_shape_is_reported_and_not_run():
    outside = [[0.0, 0.0], [SMALL.x_max + 1.0, 0.0], [0.0, 1.0]]
    results = simulate(SMALL, [outside, None, [[0.0, 0.0], [1.0, 0.0]]], N, device="cpu")
    assert [result["ok"] for result in results] == [False, True, False]
    assert "inside" in results[0]["error"] and "points" in results[2]["error"]
    assert results[1] == simulate(SMALL, [None], N, device="cpu")[0]


def test_unstable_flow_is_reported():
    storm = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=4.0, wind_speed=0.4, reynolds=1e6)
    result = simulate(storm, [None], N, device="cpu")[0]
    assert result == {"ok": False, "error": "the flow became unstable for this shape"}


def test_a_whole_cell_across_the_wind_changes_nothing():
    # Top and bottom are periodic, so moving the body by one cell across the wind is the same flow.
    base, moved = (simulate(SMALL, [KITE, None], N, device="cpu", offset=offset) for offset in ((0.0, 0.0), (0.0, 1.0)))
    assert [r["drag"] for r in base] == [r["drag"] for r in moved]


def test_a_part_of_a_cell_changes_the_score_only_a_little():
    base, moved = (simulate(SMALL, [KITE], N, device="cpu", offset=offset)[0] for offset in ((0.0, 0.0), (0.5, 0.5)))
    assert base["drag"] != moved["drag"] and abs(moved["drag"] / base["drag"] - 1.0) < 0.2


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
