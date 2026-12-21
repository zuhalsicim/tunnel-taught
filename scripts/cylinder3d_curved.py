# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""One curved-wall 3D cylinder run. Writes results/cylinder3d_curved.json from the solver.

Same grid as results/cylinder3d_coarse.json (about 6 cells across the diameter, Re 20).
That file is the earlier halfway-bounce-back measurement and is not rewritten: this solver
puts a Bouzidi wall on the cylinder. The new file is a passed benchmark only when its
drag and lift are inside the Schaefer and Turek interval.
"""

import json
import sys
from pathlib import Path

import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught.cylinder3d import run_channel  # noqa: E402

wp.config.log_level = wp.LOG_WARNING


def main() -> None:
    result = run_channel(
        reynolds=20.0,
        cells_across_diameter=6,
        umax_lattice=0.08,
        flow_throughs=2.0,
        damping_diameters=3.0,
        device="cpu",
        progress=True,
    )
    if not result.get("stable") or result.get("drag_mean") is None:
        print(json.dumps({"stable": False, "error": result.get("error")}), flush=True)
        raise SystemExit(1)
    path = ROOT / "results" / "cylinder3d_curved.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "wrote": path.name,
                "drag_mean": result["drag_mean"],
                "lift_mean": result["lift_mean"],
                "strouhal": result["strouhal"],
                "comparison": result["comparison"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
