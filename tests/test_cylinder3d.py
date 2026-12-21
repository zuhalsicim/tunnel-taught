# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The coarse 3D cylinder file is a measurement, not a passed benchmark."""

import json
import math
from pathlib import Path

import numpy as np

from tunnel_taught import cylinder3d
from tunnel_taught.cylinder3d import (
    CX_H,
    CY_H,
    CZ_H,
    channel_grid,
    classify_run,
    cylinder_wall,
    lattice_ok,
    run_channel,
)

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "results" / "cylinder3d_coarse.json"
CURVED = ROOT / "results" / "cylinder3d_curved.json"


def test_lattice_is_d3q19() -> None:
    assert lattice_ok()
    assert cylinder3d.FLUID == 0
    assert cylinder3d.CYLINDER == 1
    assert cylinder3d.LENGTH == 2.5
    assert cylinder3d.HEIGHT == 0.41
    assert cylinder3d.DIAMETER == 0.1
    assert cylinder3d.RADIUS == 0.05
    assert (cylinder3d.CENTER_X, cylinder3d.CENTER_Y) == (0.5, 0.2)
    assert len(cylinder3d.PA_H) == len(cylinder3d.PO_H) == 9
    wall, solid = cylinder_wall(25, 8, 8, 0.41 / 8)
    assert wall.shape == (19, 25, 8, 8)
    assert solid.shape == (25, 8, 8)


def test_recorded_coarse_run_is_not_a_passed_benchmark() -> None:
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    for key in (
        "drag_mean",
        "lift_mean",
        "lift_max",
        "drag_max",
        "strouhal",
        "reynolds",
        "grid",
        "limits",
        "comparison",
        "stable",
    ):
        assert key in record
    assert record["stable"] is True
    assert record["coarse_run"] is True
    assert record["benchmark_passed"] is False
    assert record["issue_42_open"] is True
    assert record["solver"] == "D3Q19"
    assert record["reynolds"] == 20.0
    assert math.isfinite(record["drag_mean"])
    assert math.isfinite(record["lift_mean"])
    assert "not a passed" in record["limits"]
    assert record["grid"]["cells_across_diameter"] < 12
    report = classify_run(record)
    assert report["benchmark_passed"] is False
    assert report["case"] == "3D-1Z"
    by_name = {row["name"]: row for row in report["figures"]}
    saved = {row["name"]: row for row in record["comparison"]["figures"]}
    for name in ("drag", "lift", "strouhal"):
        assert by_name[name]["side"] == saved[name]["side"]
        assert by_name[name]["value"] == saved[name]["value"]
    assert by_name["drag"]["side"] == "above"
    assert by_name["lift"]["side"] == "above"
    assert by_name["strouhal"]["side"] == "not_measured"
    assert record["strouhal"] is None
    assert record["drag_mean"] > by_name["drag"]["high"]
    assert record["lift_mean"] > by_name["lift"]["high"]


def test_recorded_curved_run_puts_drag_inside_and_lift_outside() -> None:
    record = json.loads(CURVED.read_text(encoding="utf-8"))
    coarse = json.loads(RECORD.read_text(encoding="utf-8"))
    assert record["stable"] is True
    assert record["benchmark_passed"] is False
    assert record["issue_42_open"] is True
    assert record["walls"].startswith("Bouzidi")
    assert record["grid"]["nx"] == coarse["grid"]["nx"]
    assert record["grid"]["ny"] == coarse["grid"]["ny"]
    assert record["grid"]["nz"] == coarse["grid"]["nz"]
    report = classify_run(record)
    assert report["benchmark_passed"] is False
    by_name = {row["name"]: row for row in report["figures"]}
    assert by_name["drag"]["side"] == "inside"
    assert by_name["lift"]["side"] == "above"
    assert by_name["strouhal"]["side"] == "not_measured"
    assert record["drag_mean"] == by_name["drag"]["value"]
    assert record["lift_mean"] == by_name["lift"]["value"]


def test_steady_ten_cell_run_is_inside_both_bands() -> None:
    record = json.loads((ROOT / "results" / "cylinder3d_3d-1z_n10.json").read_text(encoding="utf-8"))
    assert record["stable"] is True
    assert record["benchmark_passed"] is True
    assert record["issue_42_open"] is True
    assert record["reynolds"] == 20.0
    assert record["umax_lattice"] == 0.04
    report = classify_run(record)
    assert report["case"] == "3D-1Z"
    assert report["benchmark_passed"] is True
    assert report["outside"] == []
    by_name = {row["name"]: row for row in report["figures"]}
    assert by_name["drag"]["side"] == "inside"
    assert by_name["lift"]["side"] == "inside"
    assert record["drag_mean"] == by_name["drag"]["value"]
    assert record["lift_mean"] == by_name["lift"]["value"]


def test_unsteady_run_stays_up_and_outside_the_band() -> None:
    record = json.loads((ROOT / "results" / "cylinder3d_3d-2z_n32.json").read_text(encoding="utf-8"))
    assert record["stable"] is True
    assert record["benchmark_passed"] is False
    assert record["reynolds"] == 100.0
    assert record["strouhal"] is None
    report = classify_run(record)
    assert report["case"] == "3D-2Z"
    assert report["benchmark_passed"] is False
    by_name = {row["name"]: row for row in report["figures"]}
    assert by_name["drag"]["side"] == "above"
    assert by_name["lift"]["side"] == "above"
    assert by_name["strouhal"]["side"] == "not_measured"
    assert record["drag_max"] == by_name["drag"]["value"]
    assert record["lift_max"] == by_name["lift"]["value"]


def test_curved_wall_meets_the_cylinder() -> None:
    grid = channel_grid(8)
    wall = grid["wall"]
    assert wall.shape[0] == 19
    assert wall.shape[1:] == (grid["nx"], grid["ny"], grid["nz"])
    assert float(wall.min()) >= 0.0
    assert float(wall.max()) <= 1.0
    assert np.any((wall > 0.0) & (wall < 1.0))
    # In-plane links are the same on every spanwise plane. A link that steps off the end
    # plane cannot keep a fraction below 1/2 there: the node behind it is outside the grid.
    for direction, cz in enumerate(CZ_H):
        if cz == 0:
            assert np.allclose(wall[direction, :, :, 0], wall[direction, :, :, -1])
        else:
            end = 0 if cz > 0 else wall.shape[3] - 1
            end_plane = wall[direction, :, :, end]
            assert not np.any((end_plane > 0.0) & (end_plane < 0.5))
    dx = grid["dx"]
    i = int(round((0.5 + 0.05 + 0.6 * dx) / dx - 0.5))
    j = int(round(0.2 / dx - 0.5))
    # Direction 2 points toward decreasing x, into the cylinder from a cell just outside it.
    assert 0.0 < wall[2, i, j, 0] <= 1.0
    # Every fluid cell whose neighbour is solid has a wall fraction on the link that joins them.
    solid = grid["solid"][:, :, 0] > 0
    nx, ny = solid.shape
    for direction in range(1, 19):
        cx, cy, cz = CX_H[direction], CY_H[direction], CZ_H[direction]
        if cz != 0 and cx == 0 and cy == 0:
            continue
        for i in range(nx):
            for j in range(ny):
                if solid[i, j]:
                    continue
                ni, nj = i + cx, j + cy
                if not (0 <= ni < nx and 0 <= nj < ny) or not solid[ni, nj]:
                    continue
                # The kernel reads wall[opposite of the unknown population], which is this direction.
                assert wall[direction, i, j, 0] > 0.0


def test_smaller_grid_runs() -> None:
    recorded = json.loads(RECORD.read_text(encoding="utf-8"))
    result = run_channel(
        reynolds=20.0,
        cells_across_diameter=4,
        umax_lattice=0.05,
        steps=2,
        device="cpu",
    )
    assert result["stable"] is True
    assert result["benchmark_passed"] is False
    assert result["coarse_run"] is True
    assert math.isfinite(result["drag_mean"])
    assert result["grid"]["nx"] < recorded["grid"]["nx"]
    assert result["grid"]["ny"] < recorded["grid"]["ny"]
    assert result["grid"]["nz"] < recorded["grid"]["nz"]


def test_classify_run_rejects_non_finite_measurements() -> None:
    report = classify_run({"reynolds": 20.0, "drag_mean": float("nan"), "lift_mean": 0.009})
    assert report["benchmark_passed"] is False
    assert report["coarse_run"] is True
    assert "drag" in report["outside"]
    by_name = {row["name"]: row for row in report["figures"]}
    assert by_name["drag"]["side"] == "non_finite"
    assert by_name["lift"]["side"] == "inside"


def test_channel_wall_takes_precedence_over_farther_cylinder_intersection() -> None:
    import warp as wp

    from tunnel_taught.cylinder3d import OPP_H, W_H, Real, step

    # Tiny 3x3x2 fluid grid with no cylinder cells, one synthetic link on k=0
    # pointing out through z=0 (cz=-1) whose cylinder wall fraction exceeds 0.5.
    nx, ny, nz = 3, 3, 2
    out_dir = next(d for d in range(1, 19) if CZ_H[d] == -1 and CX_H[d] != 0)
    in_dir = OPP_H[out_dir]
    src_np = np.zeros((19, nx, ny, nz), dtype=np.float64)
    for q, w in enumerate(W_H):
        src_np[q] = w
    # Perturb the outgoing population on (1, 1, 0) so bounce-back vs Bouzidi differ.
    src_np[out_dir, 1, 1, 0] = W_H[out_dir] + 0.05
    wall_np = np.zeros((19, nx, ny, nz), dtype=np.float64)
    wall_np[out_dir, 1, 1, 0] = 0.75

    solid_np = np.zeros((nx, ny, nz), dtype=np.uint8)
    inlet_np = np.zeros((ny, nz), dtype=np.float64)
    ramp_np = np.zeros(1, dtype=np.float64)
    om_np = np.ones(nx, dtype=np.float64)
    force_np = np.zeros((1, 3), dtype=np.int64)
    unstable_np = np.zeros(1, dtype=np.int32)

    src = wp.array(src_np, dtype=Real, device="cpu")
    dst = wp.zeros_like(src)
    force = wp.array(force_np, dtype=wp.int64, device="cpu")
    wp.launch(
        step,
        dim=(nx, ny, nz),
        inputs=[
            src,
            wp.array(solid_np, dtype=wp.uint8, device="cpu"),
            wp.array(inlet_np, dtype=Real, device="cpu"),
            wp.array(ramp_np, dtype=Real, device="cpu"),
            wp.array(wall_np, dtype=Real, device="cpu"),
            wp.array(om_np, dtype=Real, device="cpu"),
            wp.array(om_np, dtype=Real, device="cpu"),
            Real(1.0),
            0,
            dst,
            force,
            wp.array(unstable_np, dtype=wp.int32, device="cpu"),
        ],
        device="cpu",
    )
    # Because the channel wall at 0.5 precedes the cylinder at 0.75, zero force is
    # credited to the cylinder and the incoming population reflects src[out_dir].
    assert np.all(force.numpy() == 0)
    assert dst.numpy()[in_dir, 1, 1, 0] > W_H[in_dir]
