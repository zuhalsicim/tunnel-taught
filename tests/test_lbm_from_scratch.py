# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Tests for the standalone from-scratch 2D Lattice-Boltzmann tutorial script."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "examples" / "lbm_from_scratch.py"


def _load_tutorial_module():
    spec = importlib.util.spec_from_file_location("lbm_from_scratch", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_lbm_from_scratch_conservation_and_fairing_drag(tmp_path: Path) -> None:
    mod = _load_tutorial_module()

    # 1. Equilibrium sums back to the input density and momentum.
    rho = np.full((6, 8), 1.05)
    ux = np.full((6, 8), 0.04)
    uy = np.full((6, 8), -0.02)
    feq = mod.equilibrium(rho, ux, uy)
    assert np.allclose(np.sum(feq, axis=0), rho, atol=1e-12)
    assert np.allclose(np.sum(feq * mod.CX[:, None, None], axis=0), rho * ux, atol=1e-12)
    assert np.allclose(np.sum(feq * mod.CY[:, None, None], axis=0), rho * uy, atol=1e-12)

    # 2. Periodic collision + streaming conserves total mass to machine precision.
    assert mod.verify_periodic_mass_conservation(nx=24, ny=16, steps=30) < 1e-12

    # 3. Streamlined fairing reduces cylinder drag on a compact tunnel and PPM export writes valid P6 bytes.
    nx, ny, radius = 96, 40, 4.0
    bare = mod.simulate_tunnel(
        mod.cylinder_mask(nx, ny, 24.0, ny / 2.0, radius), 2.0 * radius, steps=260, avg_window=60
    )
    fairing = mod.simulate_tunnel(
        mod.fairing_mask(nx, ny, 24.0, ny / 2.0, radius), 2.0 * radius, steps=260, avg_window=60
    )
    assert 0.5 < float(bare["cd"]) < 4.0
    assert float(fairing["cd"]) < float(bare["cd"])

    ppm = tmp_path / "wake.ppm"
    mod.write_ppm(ppm, fairing["speed"], fairing["solid"], 0.06)
    raw = ppm.read_bytes()
    header = f"P6\n{nx} {ny}\n255\n".encode("ascii")
    assert raw.startswith(header)
    assert len(raw) == len(header) + nx * ny * 3
