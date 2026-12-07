"""Entry 32 on Kaggle's two T4 cards: one student taught on the tasks without the exam's cargo, then its exam.

  python kaggle/school_2.py lfm3 --hours 6.5      (from kaggle/school-2-lfm3, after the clone)
  python kaggle/school_2.py qwen --hours 4 --smoke

The language model learns on the first card and the practice judge runs on the second. After training, two
stages sit the exam at once, each with its model and its tunnel on one card. LFM3-1.7B sat the exam as it comes
in entry 20, at the same revision, so only its two taught stages sit here; Qwen3.5-4B sits all three.

A T4 has no bfloat16, so the weights are float16 and the adapters learn in float32 under automatic mixed
precision with a loss scale, as the trainers do for float16. Everything lands in /kaggle/working.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path("/kaggle/working")
# The newest versions on 7 December 2026, as in entry 20. torch is the one Kaggle brings; the first line names it.
PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "trackio==0.46.0", "datasets", "accelerate",
            "warp-lang==1.20.0", "cma"]
# The model, its row on the board and the answers per forward pass that fit a T4's 15 GB beside the optimiser.
STUDENTS = {"lfm3": ("LiquidAI/LFM3-1.7B", "lfm3-1.7b", 8, "sft,grpo"),
            "qwen": ("Qwen/Qwen3.5-4B", "qwen3.5-4b", 2, "base,sft,grpo")}

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("student", choices=STUDENTS)
parser.add_argument("--hours", type=float, required=True, help="the most time GRPO may take")
parser.add_argument("--steps", type=int, default=300)
parser.add_argument("--smoke", action="store_true")
# A probe at full size before the run: --sft-steps 4 --steps 2 --attempts 1 times every part.
args, more = parser.parse_known_args()
model, name, batch, sit = STUDENTS[args.student]
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *PACKAGES], check=True)
versions = subprocess.run([sys.executable, "-c", "import torch, trl, transformers, peft; print(torch.__version__, "
                           "trl.__version__, transformers.__version__, peft.__version__, torch.version.cuda)"],
                          check=True, capture_output=True, text=True).stdout.split()
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True).stdout
print(json.dumps({"student": model, "commit": commit.strip(), "torch": versions[0], "trl": versions[1],
                  "transformers": versions[2], "peft": versions[3], "cuda": versions[4]}), flush=True)
subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv"], check=False)
subprocess.run([sys.executable, "school/run_all.py", "--out", str(OUT / "designer"), "--tar",
                str(OUT / f"{args.student}.tar"), "--where", "Kaggle (NVIDIA T4)", "--model", model, "--name", name,
                "--suffix", "-fair", "--data", "results/school/fair", "--no-lone-cargo", "--dtype", "float16",
                "--batch", str(batch), "--lm", "cuda:0", "--tunnel", "cuda:1", "--sit", sit,
                "--sit-on", "cuda:0,cuda:1", "--no-guesser", "--steps", str(args.steps), "--hours", str(args.hours),
                *(["--smoke"] if args.smoke else []), *more],
               cwd=ROOT, check=True, env={**os.environ, "TOKENIZERS_PARALLELISM": "false"})
