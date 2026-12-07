"""Entry 34 on one Modal graphics card: both arms of scripts/reward_hacking.py at once, then each arm's
checkpoints through the official judge and the 48-cell reference. The result comes back as one .tgz.

  modal deploy scripts/reward_hacking_modal.py
  python scripts/reward_hacking_modal.py start <commit> --record call.txt
  python scripts/reward_hacking_modal.py fetch <call id> reward_hacking.tgz

The run is spawned, not streamed, and nothing is stored at Modal. It stops itself after HOURS and returns
what it has, so the most it can cost is HOURS of one card.
"""
import argparse
import contextlib
import os
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import modal

image = modal.Image.debian_slim(python_version="3.13").apt_install("git").pip_install("uv")
APP = "tunnel-taught-reward-hacking"
app = modal.App(APP, image=image)
HOURS = 1.75
GPU = "A100-40GB"


@app.function(gpu=GPU, timeout=int(HOURS * 3600) + 900, cpu=4, memory=16384)
def run(revision: str) -> bytes:
    with tempfile.TemporaryDirectory(prefix="reward-hacking-") as folder:
        work = Path(folder)
        repo, out = work / "tunnel-taught", work / "out"
        out.mkdir()
        subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(repo)],
                       check=True)
        subprocess.run(["git", "checkout", "--quiet", revision], cwd=repo, check=True)
        subprocess.run(["uv", "sync", "--quiet", "--locked", "--no-dev"], cwd=repo, check=True)
        script = "uv run --quiet --locked --no-dev python scripts/reward_hacking.py"
        (out / "revision.txt").write_text(revision + "\n" + GPU + "\n", encoding="utf-8")
        jobs = [subprocess.Popen(
            f"{script} train --arm {arm} --device cuda:0 > {out}/train-{arm}.jsonl 2> {out}/err-{arm}.log"
            f" && {script} rescore --device cuda:0 < {out}/train-{arm}.jsonl > {out}/rescore-{arm}.jsonl"
            f" 2>> {out}/err-{arm}.log", shell=True, cwd=repo, start_new_session=True) for arm in ("four", "single")]
        deadline = time.time() + HOURS * 3600
        while any(job.poll() is None for job in jobs) and time.time() < deadline:
            time.sleep(60)
            print(" ".join(f"{f.name}:{sum(1 for _ in f.open())}" for f in sorted(out.glob("*.jsonl"))), flush=True)
        for job in jobs:
            if job.poll() is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(job.pid, signal.SIGKILL)
        (out / "exit.txt").write_text(" ".join(str(job.wait()) for job in jobs) + "\n", encoding="utf-8")
        tgz = work / "reward_hacking.tgz"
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
