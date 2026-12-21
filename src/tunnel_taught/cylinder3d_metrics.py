# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Schaefer-Turek 3D benchmark bands, TRT relaxation profiles, and force-history metrics."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .cylinder3d_kernel import CX_H, CY_H, CZ_H, FLUID, W_H

# Published intervals, Schaefer and Turek 1996, last row of Table 7 (3D-1Z) and Table 9 (3D-2Z).
# Comparison only. Nothing here is a force this solver computed.
BANDS: dict[float, dict[str, Any]] = {
    20.0: {
        "case": "3D-1Z",
        "table": 7,
        "quantity": {"drag": "drag_mean", "lift": "lift_mean"},
        "drag": (6.05, 6.25),
        "lift": (0.008, 0.010),
        "strouhal": None,
    },
    100.0: {
        "case": "3D-2Z",
        "table": 9,
        "quantity": {"drag": "drag_max", "lift": "lift_max", "strouhal": "strouhal"},
        "drag_max": (3.29, 3.31),
        "lift_max": (-0.011, -0.008),
        "strouhal": (0.29, 0.35),
    },
}


def _side(value: float | None, band: tuple[float, float] | None) -> str:
    if value is None or band is None:
        return "not_measured"
    if not math.isfinite(value):
        return "non_finite"
    low, high = band
    if value > high:
        return "above"
    if value < low:
        return "below"
    return "inside"


def classify_run(record: dict[str, Any]) -> dict[str, Any]:
    """Compare a recorded run with the published interval for its Reynolds number."""
    bands = BANDS[float(record["reynolds"])]
    figures = []
    for name in ("drag", "lift", "strouhal"):
        quantity = bands["quantity"].get(name, name)
        value = record.get(quantity)
        value = None if value is None else float(value)
        if name == "strouhal":
            band = bands["strouhal"]
        elif name == "drag":
            band = bands["drag"] if "drag" in bands else bands["drag_max"]
        else:
            band = bands["lift"] if "lift" in bands else bands["lift_max"]
        figures.append(
            {
                "name": name,
                "quantity": quantity,
                "value": value,
                "low": None if band is None else band[0],
                "high": None if band is None else band[1],
                "side": _side(value, band),
            }
        )
    inside = [row["name"] for row in figures if row["side"] == "inside"]
    outside = [row["name"] for row in figures if row["side"] in ("above", "below", "non_finite")]
    required = {"drag", "lift"} if float(record["reynolds"]) < 50.0 else {"drag", "lift", "strouhal"}
    passed = required <= set(inside) and not outside
    return {
        "case": bands["case"],
        "figures": figures,
        "inside": inside,
        "outside": outside,
        "coarse_run": not passed,
        "benchmark_passed": passed,
    }


def equilibrium(ux: np.ndarray, uy: np.ndarray, uz: np.ndarray) -> np.ndarray:
    """Populations at density 1. ``ux`` has shape (nx, ny, nz); the result is (19, nx, ny, nz)."""
    speed_sq = ux * ux + uy * uy + uz * uz
    out = np.empty((19, *ux.shape), dtype=np.float64)
    for q, weight in enumerate(W_H):
        cu = CX_H[q] * ux + CY_H[q] * uy + CZ_H[q] * uz
        out[q] = weight * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * speed_sq)
    return out


def relaxation_rates(
    nx: int,
    umean: float,
    diameter_cells: float,
    reynolds: float,
    damping_diameters: float,
) -> tuple[float, np.ndarray, np.ndarray]:
    """Even and odd rates per column, with viscosity damping near the outlet."""
    nu = umean * diameter_cells / reynolds
    way = np.zeros(nx)
    damp_cells = damping_diameters * diameter_cells
    if damp_cells > 0.0:
        column = np.arange(nx) + 0.5
        way = np.clip((column - (nx - damp_cells)) / damp_cells, 0.0, 1.0)
    thicker = 1.0 + (max(reynolds / 4.0, 1.0) - 1.0) * way**2
    tau_p = 3.0 * nu * thicker + 0.5
    tau_m = 0.5 + (3.0 / 16.0) / (tau_p - 0.5)
    return nu, 1.0 / tau_p, 1.0 / tau_m


def _strouhal(cl: np.ndarray, umean: float, diameter_cells: float) -> tuple[float | None, float | None]:
    """Strouhal number from upward crossings of the mean lift, when the periods agree."""
    half = cl[len(cl) // 2 :]
    if len(half) < 8:
        return None, None
    mean = float(half.mean())
    upward = np.nonzero((half[:-1] < mean) & (half[1:] >= mean))[0]
    if len(upward) < 3:
        return None, None
    periods = np.diff(upward.astype(np.float64))
    period = float(periods.mean())
    if period <= 1.0 or float(periods.std()) > 0.35 * period:
        return None, None
    return diameter_cells / (umean * period), period


def drag_scale(umean: float, diameter_cells: float, height_cells: float) -> float:
    """Coefficient scale: 2 / (U_mean^2 * diameter * height)."""
    return 2.0 / (umean * umean * diameter_cells * height_cells)


def summarise_forces(force: np.ndarray, umean: float, diameter_cells: float, height_cells: float) -> dict[str, Any]:
    """Drag, lift and Strouhal from the momentum-exchange history. Force is in lattice units."""
    scale = drag_scale(umean, diameter_cells, height_cells)
    cd = force[:, 0] * scale
    cl = force[:, 1] * scale
    half = len(cd) // 2
    window = slice(half, None)
    st, period = _strouhal(cl, umean, diameter_cells)
    if period is not None:
        mean = float(cl[window].mean())
        upward = np.nonzero((cl[window][:-1] < mean) & (cl[window][1:] >= mean))[0]
        window = slice(half + int(upward[0]), half + int(upward[-1]) + 1)
    cd_w = cd[window]
    cl_w = cl[window]
    return {
        "drag_max": float(cd_w.max()),
        "drag_min": float(cd_w.min()),
        "drag_mean": float(cd_w.mean()),
        "lift_max": float(cl_w.max()),
        "lift_min": float(cl_w.min()),
        "lift_mean": float(cl_w.mean()),
        "spanwise_mean": float((force[window, 2] * scale).mean()),
        "strouhal": st,
        "period_steps": period,
        "samples": int(cd_w.size),
    }


def monitor_fluid(pop: np.ndarray, solid: np.ndarray) -> tuple[float, float, float]:
    """Mean density, maximum speed and minimum density on fluid cells."""
    fluid = solid == FLUID
    samples = pop[:, fluid]
    rho = samples.sum(axis=0)
    jx = sum(CX_H[q] * samples[q] for q in range(19))
    jy = sum(CY_H[q] * samples[q] for q in range(19))
    jz = sum(CZ_H[q] * samples[q] for q in range(19))
    speed = np.sqrt((jx / rho) ** 2 + (jy / rho) ** 2 + (jz / rho) ** 2)
    return float(rho.mean()), float(speed.max()), float(rho.min())
