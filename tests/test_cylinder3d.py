"""The coarse 3D cylinder file is a measurement, not a passed benchmark."""

import json
import math
from pathlib import Path

from tunnel_taught.cylinder3d import classify_run, lattice_ok, run_channel

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "results" / "cylinder3d_coarse.json"


def test_lattice_is_d3q19() -> None:
    assert lattice_ok()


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
