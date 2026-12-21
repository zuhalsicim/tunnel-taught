# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The drag floor of entry 29 on the two T4 cards of a Kaggle session.

  kaggle kernels push -p kaggle/floor --accelerator NvidiaTeslaT4
  kaggle kernels output zuhalsicim/tunnel-taught-floor -p <a folder>

The gradient check, then the two descents side by side (one card each), then the official judge, the
48-cell reference and the taller tunnels for their ends. The files it leaves belong in results/drag_floor/.
The first line it prints names the commit that ran.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REVISION = "main"
REPO = "tunnel-taught"
OUT = Path.cwd()
# "smoke" runs two steps of each descent and nothing after them, to time one step on these cards.
MODE = "full"

clone = Path(tempfile.mkdtemp()) / REPO
subprocess.run(["git", "clone", "--quiet", f"https://github.com/zuhalsicim/{REPO}", str(clone)], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=clone, check=True)
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=clone, check=True, capture_output=True, text=True).stdout
print(json.dumps({"check": "what ran", "revision": REVISION, "commit": commit.strip(), "mode": MODE}), flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv"], check=True)
subprocess.run([sys.executable, "-m", "uv", "sync", "--quiet", "--locked", "--no-dev"], cwd=clone, check=True)
cards = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).stdout.strip().splitlines()
print(json.dumps({"cards": cards}), flush=True)


def start(card: int, into: str, *arguments: str, double: bool = False) -> subprocess.Popen:
    """One command of scripts/drag_floor.py on one card, its output into a file of the kernel."""
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(card % len(cards))}
    if double:
        env["TUNNEL_TAUGHT_DOUBLE"] = "1"
    command = [sys.executable, "-m", "uv", "run", "--quiet", "--locked", "--no-dev", "python",
               "scripts/drag_floor.py", *arguments]
    return subprocess.Popen(command, cwd=clone, env=env, stdout=(OUT / into).open("w", encoding="utf-8"),
                            stderr=(OUT / (into + ".err")).open("w", encoding="utf-8"))


def wait(*processes: subprocess.Popen) -> None:
    failed = []
    for process in processes:
        process.wait()
        name = process.args[-1] if process.args else ""
        print(json.dumps({"finished": name, "code": process.returncode}), flush=True)
        if process.returncode != 0:
            failed.append((name, process.returncode))
    if failed:
        raise RuntimeError(f"descent step failed: {failed}")


if MODE == "smoke":
    wait(start(0, "smoke_best.jsonl", "descend", "best", "steps=1"),
         start(1, "smoke_bare.jsonl", "descend", "bare", "steps=1"))
    sys.exit()

wait(start(0, "check.jsonl", "check", double=True))
best = start(0, "descent_best.jsonl", "descend", "best", "steps=60", "step=0.02", "end_step=0.003", "hours=7")
bare = start(1, "descent_bare.jsonl", "descend", "bare", "steps=110", "step=0.05", "end_step=0.003", "hours=8")
try:
    wait(best)
    wait(start(0, "memory.jsonl", "memory"))
finally:
    wait(bare)  # if the first card fails, the second card's descent still ends before the last copy
descents = [str(OUT / "descent_best.jsonl"), str(OUT / "descent_bare.jsonl")]
wait(start(0, "score.jsonl", "score", *descents), start(1, "heights.jsonl", "heights", *descents))
