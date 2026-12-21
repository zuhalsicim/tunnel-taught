# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The designer's training and its exam on one Modal graphics card: school/run_all.py, with the result kept by
Modal until it is fetched.

  modal deploy school/modal_run.py
  python school/modal_run.py start <commit> --record call.txt    (prints the call's id and writes it down)
  python school/modal_run.py fetch <call id> designer.tar         (waits for the result and writes it)

The run is spawned, not streamed: a laptop that loses its connection during six hours costs nothing, and the
result is fetched later by the call's id. Nothing else is stored at Modal, and no token of any other service
goes there. Weights are put on the Hub from here.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

import modal

PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "trackio==0.46.0", "datasets", "accelerate",
            "warp-lang==1.20.0", "numpy==2.5.5", "cma", "torch==2.15.0"]
image = modal.Image.debian_slim(python_version="3.13").apt_install("git").pip_install(*PACKAGES)
APP = "tunnel-taught-school"
app = modal.App(APP, image=image)


# An A10 has twice the memory bandwidth of an L4 for a third more per hour, and generating answers is most of
# GRPO's time. The timeout is the most a run may cost.
@app.function(gpu="A10", timeout=7 * 3600, cpu=2, memory=24576)
def train(revision: str, steps: int, hours: float, smoke: bool) -> bytes:
    # Modal may hand a second call to a container that is still warm from the first: each call works in a
    # folder of its own, removed with the models in it once the tar is read.
    with tempfile.TemporaryDirectory(prefix="school-") as folder:
        work = Path(folder)
        repo, tar, out = work / "tunnel-taught", work / "designer.tar", work / "designer"
        subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(repo)],
                       check=True)
        subprocess.run(["git", "checkout", "--quiet", revision], cwd=repo, check=True)
        subprocess.run(["python", "school/run_all.py", "--out", str(out), "--tar", str(tar), "--steps", str(steps),
                        "--hours", str(hours), "--where", "Modal (NVIDIA A10)", *(["--smoke"] if smoke else [])],
                       cwd=repo, check=True)
        return tar.read_bytes()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start")
    start.add_argument("revision")
    start.add_argument("--record", type=Path, required=True)
    start.add_argument("--steps", type=int, default=300)
    start.add_argument("--hours", type=float, default=3.5)
    start.add_argument("--smoke", action="store_true")
    fetch = commands.add_parser("fetch")
    fetch.add_argument("call")
    fetch.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.command == "start":
        call = modal.Function.from_name(APP, "train").spawn(args.revision, args.steps, args.hours, args.smoke)
        args.record.write_text(call.object_id + "\n", encoding="utf-8")
        print(call.object_id)
    else:
        args.out.write_bytes(modal.FunctionCall.from_id(args.call).get())
        print(f"{args.out}: {args.out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
