# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Entry 32 on Kaggle's two T4 cards: the students taught on the tasks without the exam's cargo, then their exam.

  python kaggle/school_2.py lfm3 qwen --hours 9.5 9.5 --sit=    (training only; kaggle/school_2_exam.py sits)
  python kaggle/school_2.py lfm3 qwen --hours 0.1 0.1 --sft-steps 4 --steps 2 --attempts 1    (a probe)

Each student has a card of its own and does everything on it: it learns, its practice judge runs, and its
stages sit the exam one after the other. The two students run side by side, so one Kaggle session holds both.
LFM3-1.7B sat the exam as it comes in entry 20, at the same revision, so only its two taught stages sit here;
Qwen3.5-4B sits all three.

A T4 has no bfloat16, so the weights are float16 and the adapters learn in float32 under automatic mixed
precision with a loss scale, as the trainers do for float16. Everything lands in /kaggle/working.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The newest versions on 7 December 2026, as in entry 20. torch is the one Kaggle brings; the first line names it.
PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "trackio==0.46.0", "datasets", "accelerate",
            "warp-lang==1.20.0", "cma"]
# The model, its row on the board, the stages that sit, and what it takes to fit a T4's 15 GB. LFM3-1.7B ran out of
# memory in its first supervised pass with 8 lessons (version 5), and in its first GRPO pass with 4 answers (version
# 6), so it takes 2 lessons and 4 answers per pass and recomputes activations.
# Qwen3.5-4B ran out of memory in GRPO twice on the test runs: with 2 answers per
# pass its 248,320-word vocabulary makes the logits of two answers alone about 3 GB, so it takes one answer per pass
# and recomputes activations; and generating 64 answers of a step at once needed 2.2 GB more than was left, and 16
# still too much, so it generates one group of 8 at a time. Every step still holds 64 answers.
STUDENTS = {"lfm3": ("LiquidAI/LFM3-1.7B", "lfm3-1.7b", "sft,grpo",
                     ["--batch", "4", "--sft-batch", "2", "--checkpointing"]),
            "qwen": ("Qwen/Qwen3.5-4B", "qwen3.5-4b", "base,sft,grpo",
                     ["--batch", "1", "--checkpointing", "--generation-batch", "8"])}

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("students", nargs="+", choices=STUDENTS)
parser.add_argument("--hours", type=float, nargs="+", required=True, help="the most time GRPO may take, each")
parser.add_argument("--steps", type=int, default=300)
parser.add_argument("--out", type=Path, default=Path("/kaggle/working"), help="where everything lands")
parser.add_argument("--mirror", type=Path, help="a folder that gets a copy of the output every ten minutes")
parser.add_argument("--platform", default="Kaggle", help="the machine as the board names it; the card is added")
args, more = parser.parse_known_args()  # anything else goes to school/run_all.py as it is
if len(set(args.students)) != len(args.students):
    parser.error("students must be unique")
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *PACKAGES], check=True)
versions = subprocess.run([sys.executable, "-c", "import torch, trl, transformers, peft; print(torch.__version__, "
                           "trl.__version__, transformers.__version__, peft.__version__, torch.version.cuda)"],
                          check=True, capture_output=True, text=True).stdout.split()
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True).stdout
print(json.dumps({"students": args.students, "commit": commit.strip(), "torch": versions[0], "trl": versions[1],
                  "transformers": versions[2], "peft": versions[3], "cuda": versions[4]}), flush=True)
subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv"], check=False)
OUT = args.out.resolve()  # the students run from ROOT, so a relative path would land somewhere else for them
OUT.mkdir(parents=True, exist_ok=True)
card_name = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], check=True, capture_output=True,
                           text=True).stdout.splitlines()[0].strip()
where = f"{args.platform} (NVIDIA {card_name.removeprefix('NVIDIA ').removeprefix('Tesla ')})"
jobs = []
for number, (student, hours) in enumerate(zip(args.students, args.hours, strict=True)):
    model, name, sit, fit = STUDENTS[student]
    # Each student sees only its own card, as cuda:0: a trainer that sees two cards in one process wraps the
    # model in DataParallel, and SFTTrainer refuses that.
    card = "cuda:0"
    log = (OUT / f"{student}.log").open("w")
    jobs.append((student, log, subprocess.Popen(
        [sys.executable, "school/run_all.py", "--out", str(OUT / student), "--tar", str(OUT / f"{student}.tar"),
         "--where", where, "--model", model, "--name", name, "--suffix=-fair",
         "--data", "results/school/fair", "--no-lone-cargo", "--dtype", "float16", *fit,
         "--lm", card, "--tunnel", card, "--sit", sit, "--sit-on", card, "--no-guesser",
         "--steps", str(args.steps), "--hours", str(hours), *more],
        cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
        env={**os.environ, "CUDA_VISIBLE_DEVICES": str(number), "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
             "TOKENIZERS_PARALLELISM": "false",
             "TRACKIO_DIR": str(OUT / student / "trackio")})))


def copy_out(last: bool) -> bool:
    """Copies the output to the mirror, e.g. a mounted Drive. The trainers write to the local disk: their SQLite logs
    do not take well to a network folder."""
    try:
        shutil.copytree(OUT, args.mirror, dirs_exist_ok=True)
        return True
    except (OSError, shutil.Error) as error:  # a file that changed while it was copied; the next copy has it
        print(json.dumps({"mirror": str(error)[:300], "last": last}), flush=True)
        return False


def mirror(stop: threading.Event) -> None:
    """A copy every ten minutes, so a runtime that ends early loses at most ten minutes."""
    while True:
        copy_out(last=False)
        if stop.wait(600):
            return


stop = threading.Event()
copier = threading.Thread(target=mirror, args=(stop,)) if args.mirror else None
if copier:
    copier.start()
codes = {}
for student, log, job in jobs:
    codes[student] = job.wait()
    log.close()
    print(json.dumps({"student": student, "exit": codes[student]}), flush=True)
    # The end of the log in the kernel's own output, for a quick look without the files.
    print("".join((OUT / f"{student}.log").read_text(errors="replace").splitlines(keepends=True)[-40:]), flush=True)
if copier:
    stop.set()
    copier.join()
    # Training has stopped, so this copy sees every final file; a copy still running at the stop may not have.
    if not copy_out(last=True):
        codes["mirror"] = 1
if any(codes.values()):
    sys.exit(f"exit codes {codes}")
