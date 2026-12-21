# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The recorded cylinder check is not a clean pass on all five figures."""

import json
from pathlib import Path

from tunnel_taught.benchmark import classify_benchmark

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "results" / "benchmark_channel.jsonl"


def test_recorded_cylinder_check_misses_the_two_drags() -> None:
    record = json.loads(RECORD.read_text(encoding="utf-8").splitlines()[0])
    report = classify_benchmark(record)
    by_name = {row["name"]: row for row in report["figures"]}

    assert report["geometry"] == "2d-channel"
    assert report["cylinder_benchmark_3d_run"] is False
    assert report["misses"] == ["steady_drag", "peak_drag"]
    assert by_name["steady_drag"]["side"] == "above"
    assert by_name["peak_drag"]["side"] == "above"
    assert by_name["steady_drag"]["value"] > by_name["steady_drag"]["high"]
    assert by_name["peak_drag"]["value"] > by_name["peak_drag"]["high"]
    for name in ("steady_lift", "peak_lift", "strouhal"):
        row = by_name[name]
        assert row["side"] == "inside"
        assert row["low"] <= row["value"] <= row["high"]
