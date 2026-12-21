# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Runnable <5s CPU/Warp wind-tunnel quickstart: bare cargo vs streamlined fairing and grid-offset check."""

from __future__ import annotations

import math
import time

from tunnel_taught import geometry, judge, tunnel
from tunnel_taught.tasks import Task

# Compact laminar tunnel for <5s CPU verification while preserving Reynolds 100 wake physics.
QUICK_TASK = Task(
    length=7.0,
    height=4.5,
    inlet_distance=1.8,
    damping_length=1.0,
    reynolds=100.0,
    wind_speed=0.08,
    flow_throughs=2.4,
)

# Nose + tail kite fairing unioned with the unit-diameter cargo at (0, 0) without widening frontal height.
FAIRING: list[list[float]] = [
    [-0.95, 0.0],
    [0.05, 0.48],
    [2.6, 0.0],
    [0.05, -0.48],
]

OUT_OF_BOX: list[list[float]] = [[-1.0, 0.1], [0.1, 0.55], [14.0, 0.0], [0.1, -0.55]]


def main() -> None:
    t0 = time.perf_counter()

    assert geometry.check(QUICK_TASK, FAIRING) is None, "Fairing should satisfy cargo and build-box constraints"
    assert geometry.check(QUICK_TASK, OUT_OF_BOX) is not None, "Out-of-box outline must be rejected"

    # 1. Coarse staircase run (8 cells/D): batch bare cargo, fairing, and invalid shape.
    bare_res, fairing_res, invalid_res = tunnel.simulate(
        QUICK_TASK, [None, FAIRING, OUT_OF_BOX], 8, judge.PRACTICE_WALLS, "cpu"
    )
    assert bare_res["ok"] and fairing_res["ok"], "Valid shapes must complete stably"
    assert not invalid_res["ok"], "Invalid outline must be refused before scoring"

    bare_drag = float(bare_res["drag"])
    fairing_drag = float(fairing_res["drag"])
    reduction_pct = 100.0 * (1.0 - fairing_drag / bare_drag)
    assert math.isfinite(bare_drag) and math.isfinite(fairing_drag)
    assert fairing_drag < bare_drag, f"Streamlined fairing ({fairing_drag:.4f}) must beat bare cargo ({bare_drag:.4f})"

    # 2. Batch-order determinism: reversing batch order yields bit-identical drag via 40-bit fixed-point sums.
    rev_fairing, rev_bare = tunnel.simulate(QUICK_TASK, [FAIRING, None], 8, judge.PRACTICE_WALLS, "cpu")
    assert rev_bare["drag"] == bare_drag, "Batch order changed bare-cargo drag"
    assert rev_fairing["drag"] == fairing_drag, "Batch order changed fairing drag"

    # 3. Finer curved-wall Bouzidi verification across two sub-cell grid offsets (10 cells/D).
    curved_offsets = [
        tunnel.simulate(QUICK_TASK, [None, FAIRING], 10, judge.OFFICIAL_WALLS, "cpu", offset)
        for offset in judge.POSITIONS[:2]
    ]
    curved_bare = sum(run[0]["drag"] for run in curved_offsets) / 2.0
    curved_fairing = sum(run[1]["drag"] for run in curved_offsets) / 2.0
    curved_spread = abs(curved_offsets[0][1]["drag"] - curved_offsets[1][1]["drag"])
    assert curved_fairing < curved_bare, "Curved-wall multi-offset evaluation must preserve fairing improvement"

    elapsed = time.perf_counter() - t0
    print(f"Tunnel-Taught CPU/Warp quickstart ({elapsed:.2f}s)")
    print(
        f"  Coarse staircase (8 cells/D):    bare={bare_drag:.4f}, "
        f"fairing={fairing_drag:.4f} (-{reduction_pct:.1f}%)"
    )
    print(
        f"  Finer Bouzidi 2-offset (10 c/D): bare={curved_bare:.4f}, "
        f"fairing={curved_fairing:.4f} (spread={curved_spread:.4f})"
    )
    print("  Invariants verified: cargo/box gate, drag reduction, batch-order determinism.")


if __name__ == "__main__":
    main()
