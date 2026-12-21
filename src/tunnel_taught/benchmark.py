# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Classify the recorded 2D Schäfer–Turek cylinder check. This does not rerun the solver.

The five figures are the ones in the README table, taken from the slowest wind of
``results/benchmark_channel.jsonl``. A figure is inside only when it lies in the closed
reference band stored in that file. Steady drag and peak drag sit above those bands.
No 3D cylinder benchmark is read or claimed here.
"""

from __future__ import annotations

from typing import Any

# run key, value key, reference block, band key
FIGURES: tuple[tuple[str, str, str, str, str], ...] = (
    ("steady_drag", "Re 20, n 40, curved, wind 0.01", "drag", "steady_reference", "drag"),
    ("steady_lift", "Re 20, n 40, curved, wind 0.01", "lift", "steady_reference", "lift"),
    ("peak_drag", "Re 100, n 40, curved, wind 0.02", "drag_max", "shedding_reference", "drag_max"),
    ("peak_lift", "Re 100, n 40, curved, wind 0.02", "lift_max", "shedding_reference", "lift_max"),
    ("strouhal", "Re 100, n 40, curved, wind 0.02", "strouhal", "shedding_reference", "strouhal"),
)


def classify_benchmark(record: dict[str, Any]) -> dict[str, Any]:
    """Say which of the five recorded figures fall inside the file's own reference bands."""
    figures: list[dict[str, Any]] = []
    for name, run_key, value_key, ref_key, band_key in FIGURES:
        value = float(record[run_key][value_key])
        low, high = (float(end) for end in record[ref_key][band_key])
        if value > high:
            side = "above"
        elif value < low:
            side = "below"
        else:
            side = "inside"
        figures.append({"name": name, "value": value, "low": low, "high": high, "side": side})
    return {
        "figures": figures,
        "misses": [row["name"] for row in figures if row["side"] != "inside"],
        "geometry": "2d-channel",
        "cylinder_benchmark_3d_run": False,
    }
