# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Adjoint drag-floor descent on one Modal A100-40GB card: gradient check, both descents (from best known
and bare cargo) in parallel, gradient memory study, official + 48-cell scoring, and tunnel-height blockage.

  uv tool run modal deploy scripts/drag_floor_modal.py
  uv tool run --with modal python scripts/drag_floor_modal.py start <commit> --record call.txt
  uv tool run --with modal python scripts/drag_floor_modal.py fetch <call id> drag_floor.tgz

Hard-capped at HOURS (1.2 h, <= ~$3 on A100-40GB) so the run stays well within remaining monthly Modal
free credit, and exits early as soon as all stages complete.
"""
import argparse
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import modal

image = modal.Image.debian_slim(python_version="3.13").apt_install("git").pip_install("uv")
APP = "tunnel-taught-drag-floor"
app = modal.App(APP, image=image)
HOURS = 1.2
DESCENT_HOURS = 0.85
GPU = "A100-40GB"


@app.function(gpu=GPU, timeout=int(HOURS * 3600) + 600, cpu=4, memory=16384)
def run(revision: str) -> bytes:
    with tempfile.TemporaryDirectory(prefix="drag-floor-") as folder:
        work = Path(folder)
        repo, out = work / "tunnel-taught", work / "out"
        out.mkdir()
        subprocess.run(
            ["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(repo)],
            check=True,
        )
        subprocess.run(["git", "checkout", "--quiet", revision], cwd=repo, check=True)
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
        ).stdout.strip()
        subprocess.run(["uv", "sync", "--quiet", "--locked", "--no-dev"], cwd=repo, check=True)
        (out / "revision.txt").write_text(f"{revision}\n{commit}\n{GPU}\n", encoding="utf-8")

        def launch(into: str, *arguments: str, double: bool = False) -> tuple[subprocess.Popen, list]:
            env = dict(os.environ)
            if double:
                env["TUNNEL_TAUGHT_DOUBLE"] = "1"
            cmd = ["uv", "run", "--quiet", "--locked", "--no-dev", "python", "scripts/drag_floor.py", *arguments]
            f_out = (out / into).open("w", encoding="utf-8")
            f_err = (out / f"{into}.err").open("w", encoding="utf-8")
            proc = subprocess.Popen(cmd, cwd=repo, env=env, stdout=f_out, stderr=f_err)
            return proc, [f_out, f_err]

        def wait_all(*items: tuple[subprocess.Popen, list], label: str) -> list[int]:
            t0 = time.time()
            procs = [p for p, _ in items]
            while any(p.poll() is None for p in procs):
                time.sleep(30)
                counts = " ".join(
                    f"{f.name}:{sum(1 for _ in f.open(encoding='utf-8'))}"
                    for f in sorted(out.glob("*.jsonl"))
                )
                print(f"[{label} {int(time.time() - t0)}s] {counts}", flush=True)
            codes = [p.wait() for p in procs]
            for _, handles in items:
                for h in handles:
                    h.close()
            print(f"[{label} done] codes={codes}", flush=True)
            return codes

        codes: dict[str, list[int]] = {}
        codes["check"] = wait_all(launch("check.jsonl", "check", double=True), label="check")
        best = launch(
            "descent_best.jsonl", "descend", "best",
            "steps=60", "step=0.02", "end_step=0.003", f"hours={DESCENT_HOURS}",
        )
        bare = launch(
            "descent_bare.jsonl", "descend", "bare",
            "steps=110", "step=0.05", "end_step=0.003", f"hours={DESCENT_HOURS}",
        )
        codes["descend"] = wait_all(best, bare, label="descend")
        codes["memory"] = wait_all(launch("memory.jsonl", "memory"), label="memory")

        descents = [
            str(p) for p in (out / "descent_best.jsonl", out / "descent_bare.jsonl")
            if p.exists() and p.stat().st_size > 0
        ]
        if descents:
            codes["eval"] = wait_all(
                launch("score.jsonl", "score", *descents),
                launch("heights.jsonl", "heights", *descents),
                label="eval",
            )

        (out / "exit.txt").write_text(
            "\n".join(f"{k}: {v}" for k, v in codes.items()) + "\n", encoding="utf-8"
        )
        tgz = work / "drag_floor.tgz"
        with tarfile.open(tgz, "w:gz") as tar:
            for f in sorted(out.iterdir()):
                tar.add(f, arcname=f.name)
        return tgz.read_bytes()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start")
    start.add_argument("revision")
    start.add_argument("--record", type=Path, required=True)
    fetch = commands.add_parser("fetch")
    fetch.add_argument("call")
    fetch.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.command == "start":
        call = modal.Function.from_name(APP, "run").spawn(args.revision)
        args.record.write_text(call.object_id + "\n", encoding="utf-8")
        print(call.object_id)
    else:
        args.out.write_bytes(modal.FunctionCall.from_id(args.call).get())
        print(f"{args.out}: {args.out.stat().st_size} bytes", file=sys.stderr)


if __name__ == "__main__":
    main()
