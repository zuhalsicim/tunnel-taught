# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""A 3D D3Q19 cylinder in a square channel.

Schaefer and Turek (1996), cases 3D-1Z (steady, Re 20) and 3D-2Z (unsteady, Re 100).
The channel is 2.5 by 0.41 by 0.41, the cylinder has diameter 0.1 and its axis is
parallel to z through (0.5, 0.2). This is the same two-relaxation-time collision as
the 2D tunnel, with the magic parameter 3/16. The cylinder uses the same Bouzidi
interpolation as the 2D curved wall. The channel walls stay halfway bounce-back.
The inlet and outlet are Zou-He velocity and pressure.

A run passes only when its drag and lift, and the Strouhal number at Re 100, fall
inside the published interval. The coarse halfway-bounce-back file stays a failed
measurement.
"""

from __future__ import annotations

import math
import time
from typing import Any

import numpy as np
import warp as wp

from .cylinder3d_kernel import (
    CENTER_X,
    CENTER_Y,
    CX_H,
    CY_H,
    CYLINDER,
    CZ_H,
    DIAMETER,
    FLUID,
    FORCE_BITS,
    HEIGHT,
    LENGTH,
    OPP_H,
    PA_H,
    PO_H,
    RADIUS,
    W_H,
    Real,
    channel_grid,
    cylinder_wall,
    lattice_ok,
    step,
)
from .cylinder3d_metrics import (
    BANDS,
    classify_run,
    drag_scale,
    equilibrium,
    monitor_fluid,
    relaxation_rates,
    summarise_forces,
)

__all__ = [
    "BANDS",
    "CENTER_X",
    "CENTER_Y",
    "CX_H",
    "CY_H",
    "CYLINDER",
    "CZ_H",
    "DIAMETER",
    "FLUID",
    "FORCE_BITS",
    "HEIGHT",
    "LENGTH",
    "OPP_H",
    "PA_H",
    "PO_H",
    "RADIUS",
    "Real",
    "W_H",
    "channel_grid",
    "classify_run",
    "cylinder_wall",
    "lattice_ok",
    "run_channel",
    "step",
]


def run_channel(
    reynolds: float = 100.0,
    cells_across_diameter: int = 8,
    umax_lattice: float = 0.1,
    flow_throughs: float = 4.0,
    steps: int | None = None,
    damping_diameters: float = 3.0,
    device: str = "cpu",
    progress: bool = False,
    monitor_stride: int = 1,
    ramp_flow_throughs: float = 1.0,
    clip_negative: bool = True,
) -> dict[str, Any]:
    """Run the cylinder. Drag and lift are coefficients from the momentum exchanged with the body.

    The mean speed in the coefficients is the benchmark mean, four ninths of the peak inlet speed,
    not a number copied from a paper. ``steps`` overrides ``flow_throughs`` for a short test.
    """
    if reynolds not in BANDS:
        raise ValueError("reynolds must be 20 or 100")
    if not lattice_ok():
        raise RuntimeError("D3Q19 velocity set failed its own check")
    grid = channel_grid(cells_across_diameter)
    nx, ny, nz = grid["nx"], grid["ny"], grid["nz"]
    dx = float(grid["dx"])
    solid = grid["solid"]
    umean = (4.0 / 9.0) * umax_lattice
    diameter_cells = float(grid["cells_across_diameter"])
    height_cells = HEIGHT / dx
    nu, om_p, om_m = relaxation_rates(nx, umean, diameter_cells, reynolds, damping_diameters)
    y = (np.arange(ny) + 0.5) * dx
    z = (np.arange(nz) + 0.5) * dx
    yy, zz = np.meshgrid(y, z, indexing="ij")
    profile = 16.0 * umax_lattice * yy * zz * (HEIGHT - yy) * (HEIGHT - zz) / HEIGHT**4
    if steps is None:
        steps = int(flow_throughs * nx / umean)
    steps = max(2, int(steps))
    if steps % 2:
        steps += 1
    block = min(200, steps)
    if block % 2:
        block -= 1
    x = (np.arange(nx) + 0.5) * dx
    ux = np.broadcast_to(profile[None, :, :], (nx, ny, nz)).copy()
    uy = np.zeros_like(ux)
    if reynolds >= 50.0:
        uy += 0.02 * umean * np.sin(4.0 * math.pi * x / grid["length"])[:, None, None]
    body = solid.astype(bool)
    ux[body] = 0.0
    uy[body] = 0.0
    start = equilibrium(ux, uy, np.zeros_like(ux))
    start[:, body] = np.array(W_H)[:, None]
    history = []
    stable = True
    reason = ""
    ran = 0
    started = time.perf_counter()
    with wp.ScopedDevice(device):
        src = wp.array(np.ascontiguousarray(start), dtype=Real)
        dst = wp.zeros_like(src)
        solid_d = wp.array(np.ascontiguousarray(solid), dtype=wp.uint8)
        inlet_d = wp.array(np.ascontiguousarray(profile), dtype=Real)
        ramp_d = wp.ones(1, dtype=Real)
        clip_value = 1.0 if clip_negative else 0.0
        ramp_steps = int(round(ramp_flow_throughs * nx / umean)) if reynolds >= 50.0 else 0
        if ramp_steps:
            ramp_d.fill_(0.0)
        wall_d = wp.array(np.ascontiguousarray(grid["wall"]), dtype=Real)
        even_d = wp.array(np.ascontiguousarray(om_p), dtype=Real)
        odd_d = wp.array(np.ascontiguousarray(om_m), dtype=Real)
        force = wp.zeros((block, 3), dtype=wp.int64)
        unstable = wp.zeros(1, dtype=wp.int32)
        wp.launch(
            step,
            dim=(nx, ny, nz),
            inputs=[src, solid_d, inlet_d, ramp_d, wall_d, even_d, odd_d, clip_value, 0],
            outputs=[dst, force, unstable],
        )
        wp.synchronize()
        if int(unstable.numpy()[0]) != 0:
            stable = False
            reason = "unstable on the first step"
        else:
            src, dst = dst, src

            def launch_block() -> None:
                force.zero_()
                unstable.zero_()
                nonlocal src, dst
                for t in range(block):
                    wp.launch(
                        step,
                        dim=(nx, ny, nz),
                        inputs=[src, solid_d, inlet_d, ramp_d, wall_d, even_d, odd_d, clip_value, t],
                        outputs=[dst, force, unstable],
                    )
                    src, dst = dst, src

            graph = None
            if not ramp_steps:
                try:
                    with wp.ScopedCapture() as capture:
                        launch_block()
                    graph = capture.graph
                except RuntimeError:
                    graph = None
            ran = 0
            stride = max(1, int(monitor_stride))
            mean_rho, max_speed, min_rho = 1.0, 0.0, 1.0
            for blocks_done, done in enumerate(range(0, steps, block), start=1):
                if ramp_steps:
                    ramp_d.fill_(min(1.0, ran / ramp_steps))
                if graph is not None:
                    try:
                        wp.capture_launch(graph)
                    except RuntimeError:
                        graph = None
                        launch_block()
                else:
                    launch_block()
                wp.synchronize()
                block_force = force.numpy().copy() / 2.0**FORCE_BITS
                history.append(block_force)
                ran = min(steps, done + block)
                check = blocks_done % stride == 0 or ran >= steps
                blown = int(unstable.numpy()[0]) != 0
                coeff = drag_scale(umean, diameter_cells, height_cells)
                drag_now = float(block_force[-1, 0] * coeff)
                lift_now = float(block_force[-1, 1] * coeff)
                if check or blown:
                    mean_rho, max_speed, min_rho = monitor_fluid(src.numpy(), solid)
                if progress and check:
                    print(
                        f"step {ran} drag {drag_now:.4f} lift {lift_now:.4f} speed {max_speed:.4f} "
                        f"rho {min_rho:.4f}..{mean_rho:.4f}",
                        flush=True,
                    )
                if (
                    not math.isfinite(drag_now)
                    or max_speed > 0.45
                    or min_rho < 0.5
                    or mean_rho > 1.5
                    or mean_rho < 0.5
                ):
                    blown = True
                    reason = "density or speed left the stable range"
                if blown:
                    stable = False
                    if not reason:
                        reason = "a cell left the stable range"
                    break
    out: dict[str, Any] = {
        "solver": "D3Q19",
        "collision": "two relaxation times, magic parameter 3/16",
        "walls": "Bouzidi curved cylinder, halfway bounce-back on the channel walls",
        "precision": "float64",
        "device": device,
        "case_request": BANDS[float(reynolds)]["case"],
        "reynolds": reynolds,
        "grid": {
            "nx": nx,
            "ny": ny,
            "nz": nz,
            "dx": dx,
            "length": grid["length"],
            "height": grid["height"],
            "depth": grid["depth"],
            "cells_across_diameter": diameter_cells,
            "cylinder_cells": int(solid.sum()),
        },
        "umax_lattice": umax_lattice,
        "umean_lattice": umean,
        "viscosity_lattice": nu,
        "tau": 0.5 + 3.0 * nu,
        "damping_diameters": damping_diameters,
        "steps": ran,
        "seconds": round(time.perf_counter() - started, 2),
        "million_cell_updates_per_second": round(
            nx * ny * nz * max(ran, 1) / max(time.perf_counter() - started, 1e-9) / 1e6, 3
        ),
        "flow_throughs_requested": flow_throughs,
        "stable": stable,
        "limits": (
            "Bouzidi cylinder. This run did not finish inside the Schaefer and Turek interval. "
            "Issue 42 stays open."
        ),
    }
    if not stable or not history:
        out["error"] = reason or "no steps were recorded"
        out["drag_max"] = None
        out["lift_max"] = None
        out["strouhal"] = None
        out["coarse_run"] = True
        out["benchmark_passed"] = False
        return out
    forces = np.concatenate(history)[:steps]
    out.update(summarise_forces(forces, umean, diameter_cells, height_cells))
    published = BANDS[float(reynolds)]
    drag_band = published["drag"] if "drag" in published else published["drag_max"]
    lift_band = published["lift"] if "lift" in published else published["lift_max"]
    out["reference_bands"] = {
        "source": "Schaefer and Turek 1996, published interval, not a force computed here",
        "table": published["table"],
        "drag": list(drag_band),
        "lift": list(lift_band),
        "strouhal": None if published["strouhal"] is None else list(published["strouhal"]),
    }
    out["comparison"] = classify_run(out)
    settled = ran * umean >= nx
    required = {"drag", "lift"} if reynolds < 50.0 else {"drag", "lift", "strouhal"}
    passed = settled and required <= set(out["comparison"]["inside"]) and not out["comparison"]["outside"]
    out["coarse_run"] = not passed
    out["benchmark_passed"] = passed
    out["issue_42_open"] = True
    if passed:
        out["limits"] = (
            "Bouzidi cylinder on this grid. Drag and lift"
            + ("" if reynolds < 50.0 else " and the Strouhal number")
            + " are inside the Schaefer and Turek interval."
        )
    else:
        out["limits"] = (
            "Bouzidi cylinder. A run is a passed benchmark only when the recorded drag and lift"
            + ("" if reynolds < 50.0 else ", and the Strouhal number,")
            + " are inside the Schaefer and Turek interval after at least one flow-through."
        )
    return out
