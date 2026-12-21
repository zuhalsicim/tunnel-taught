# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Time the 3D cylinder on the graphics card this kernel was given.

  kaggle kernels push -p kaggle/cylinder3d-speed --accelerator NvidiaTeslaT4

The same file on a Colab runtime with an L4 records that card instead. One cylinder
is timed, so the batch size is 1. The line it prints is the speed.
"""

import json
import subprocess
import sys
from pathlib import Path

REVISION = "fix/d3q19-curved"
REPO = "tunnel-taught"
CLONE = "https://github.com/nubabanu/tunnel-taught"

subprocess.run(["git", "clone", "--quiet", CLONE], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
commit = subprocess.run(
    ["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True
).stdout.strip()
print(json.dumps({"check": "what ran", "revision": REVISION, "commit": commit}), flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv"], check=True)
measure = r"""
import json
import warp as wp
from tunnel_taught.cylinder3d import run_channel

wp.init()
device = wp.get_device("cuda")
# One compile, then the timed run. One cylinder, so the batch size is 1.
run_channel(
    reynolds=20.0, cells_across_diameter=10, umax_lattice=0.04,
    steps=200, device="cuda", monitor_stride=50,
)
timed = run_channel(
    reynolds=20.0, cells_across_diameter=10, umax_lattice=0.04,
    steps=2000, device="cuda", monitor_stride=50,
)
print(json.dumps({
    "device": device.name,
    "device_alias": str(device),
    "batch_size": 1,
    "cells_across_diameter": 10,
    "steps": timed["steps"],
    "seconds": timed["seconds"],
    "million_cell_updates_per_second": timed["million_cell_updates_per_second"],
    "grid": {key: timed["grid"][key] for key in ("nx", "ny", "nz")},
}))
"""
script = Path(REPO) / "_speed.py"
script.write_text(measure, encoding="utf-8")
subprocess.run(
    [sys.executable, "-m", "uv", "run", "--quiet", "--locked", "--no-dev", "python", "_speed.py"],
    cwd=REPO,
    check=True,
)
