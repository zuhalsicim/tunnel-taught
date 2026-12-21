# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Entry 32's exam: stages of the school-2 students sit, one after the other, on one card.

  python kaggle/school_2_exam.py --card 1 --sit qwen:base qwen:sft qwen:grpo \\
      --hub qwen=ZuhalSicim/tunnel-taught-qwen3.5-designer@9c16220
  python kaggle/school_2_exam.py --card 0 --sit lfm3:sft lfm3:grpo        (adapters from a Kaggle input tar)

Ten attempts of every stage do not fit into a twelve-hour session next to the training, so the exam runs on
its own: on the second card of a session that trains, or in a session of its own. Each taught model is rebuilt
as training built it (school/rebuild_designer.py), in float16 on the card it sits on, sits, and is deleted.
The adapters come from the training run's tar among the session's inputs, or from the Hub at a fixed commit.
"""
import argparse
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"lfm3": ("LiquidAI/LFM3-1.7B", "lfm3-1.7b"), "qwen": ("Qwen/Qwen3.5-4B", "qwen3.5-4b")}


def adapters(student: str, hub: dict[str, str], out: Path) -> Path:
    """The folder with the student's sft-adapter/ and grpo-adapter/."""
    if student in hub:
        repo, _, revision = hub[student].partition("@")
        return Path(snapshot_download(repo, revision=revision or None, local_dir=out / "taught" / student))
    tar = next(Path("/kaggle/input").rglob(f"{student}.tar"))
    with tarfile.open(tar) as packed:
        packed.extractall(out / "taught" / student, filter="data")
    return out / "taught" / student / "designer"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sit", nargs="+", required=True, help="student:stage, in the order they sit")
    parser.add_argument("--card", type=int, default=0, help="the card these sittings use")
    parser.add_argument("--hub", nargs="*", default=[], help="student=repo@commit, adapters from the Hub")
    parser.add_argument("--attempts", type=int, default=10)
    parser.add_argument("--out", type=Path, default=Path("/kaggle/working"))
    parser.add_argument("--where", default="Kaggle (NVIDIA T4)", help="the machine as the board names it")
    args = parser.parse_args()
    hub = dict(item.split("=", 1) for item in args.hub)
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(args.card), "TOKENIZERS_PARALLELISM": "false"}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True)
    print(json.dumps({"commit": commit.stdout.strip(), "card": args.card, "sit": args.sit, "hub": hub}), flush=True)
    (args.out / "attempts").mkdir(parents=True, exist_ok=True)
    folders: dict[str, Path] = {}
    failed = []
    for item in args.sit:
        student, stage = item.split(":")
        base, name = MODELS[student]
        row = name if stage == "base" else f"{name}-fair-{stage}"
        weights = base
        if stage != "base":
            if student not in folders:
                folders[student] = adapters(student, hub, args.out)
            weights = str(args.out / "models" / row)
            subprocess.run([sys.executable, "school/rebuild_designer.py", base, str(folders[student]), stage, weights],
                           cwd=ROOT, env=env, check=True)
        with (args.out / "attempts" / f"{row}.jsonl").open("w") as lines:
            code = subprocess.run([sys.executable, "school/sit_exam.py", weights, row, "--attempts",
                                   str(args.attempts), "--where", args.where, "--dtype", "float16", "--lm", "cuda:0",
                                   "--tunnel", "cuda:0"], cwd=ROOT, env=env, stdout=lines).returncode
        print(json.dumps({"sat": row, "exit": code}), flush=True)
        if code:
            failed.append(row)
        if stage != "base":
            subprocess.run(["rm", "-rf", weights], check=True)  # the output keeps only what leaves the machine
    if failed:  # an empty or partial sitting must not look like a finished one
        sys.exit(f"sittings that failed: {failed}")
