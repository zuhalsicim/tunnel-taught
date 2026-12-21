# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Run one 3D cylinder case and write its JSON measurement record.

The grid is set by how many cells cross the diameter. A run is a passed benchmark
only when drag, lift and, at Re 100, the Strouhal number sit inside the published
interval. Issue 42 stays open until both 3D-1Z and 3D-2Z do.

By default, configurable runs write under ``results/experiments/`` so they do not
overwrite committed regression fixtures. Pass ``--overwrite-fixture`` to regenerate
``results/cylinder3d_<case>_n<cells>.json`` explicitly, or ``--output PATH`` for a
custom destination.
"""

import argparse
import json
import sys
from pathlib import Path

import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught.cylinder3d import run_channel  # noqa: E402

wp.config.log_level = wp.LOG_WARNING


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one 3D cylinder case.")
    parser.add_argument("reynolds", nargs="?", type=float, default=20.0, help="Reynolds number (20 or 100).")
    parser.add_argument("cells", nargs="?", type=int, default=10, help="Cells across the cylinder diameter.")
    parser.add_argument("flow_throughs", nargs="?", type=float, default=1.5, help="Flow-throughs to simulate.")
    parser.add_argument("umax", nargs="?", type=float, default=0.05, help="Peak inlet lattice speed.")
    parser.add_argument("--damping-diameters", type=float, default=3.0, help="Outlet sponge length in diameters.")
    parser.add_argument("--device", default="cpu", help="Warp device alias (e.g. cpu, cuda:0).")
    parser.add_argument("--ramp-flow-throughs", type=float, default=1.0, help="Inlet ramp duration in flow-throughs.")
    parser.add_argument(
        "--no-clip-negative",
        action="store_true",
        help="Disable halfway bounce-back fallback on negative Bouzidi extrapolations.",
    )
    parser.add_argument(
        "--overwrite-fixture",
        action="store_true",
        help="Write directly to results/cylinder3d_<case>_n<cells>.json instead of results/experiments/.",
    )
    parser.add_argument("-o", "--output", type=Path, default=None, help="Explicit output JSON path.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    result = run_channel(
        reynolds=args.reynolds,
        cells_across_diameter=args.cells,
        umax_lattice=args.umax,
        flow_throughs=args.flow_throughs,
        damping_diameters=args.damping_diameters,
        device=args.device,
        progress=True,
        monitor_stride=5,
        ramp_flow_throughs=args.ramp_flow_throughs,
        clip_negative=not args.no_clip_negative,
    )
    case = str(result.get("case_request", "3d")).lower()
    if args.output is not None:
        path = args.output
    elif args.overwrite_fixture:
        path = ROOT / "results" / f"cylinder3d_{case}_n{args.cells}.json"
    else:
        path = ROOT / "results" / "experiments" / f"cylinder3d_{case}_n{args.cells}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "wrote": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                "stable": result.get("stable"),
                "drag_mean": result.get("drag_mean"),
                "drag_max": result.get("drag_max"),
                "lift_mean": result.get("lift_mean"),
                "lift_max": result.get("lift_max"),
                "strouhal": result.get("strouhal"),
                "benchmark_passed": result.get("benchmark_passed"),
                "comparison": result.get("comparison"),
            }
        ),
        flush=True,
    )
    if not result.get("stable"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
