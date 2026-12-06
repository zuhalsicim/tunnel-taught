"""The designer's training and its exam on Kaggle's two T4 cards: the language model on the first, the
tunnel on the second.

  kaggle kernels push -p kaggle/school-train --accelerator NvidiaTeslaT4

It reads the search of the kernel tunnel-taught-school-data, runs school/train_designer.py, then lets the
model sit the exam three times over: as it came, after the supervised stage and after reinforcement. The
weights, every measurement and the attempts land in designer/ of the kernel's output.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REVISION = "teach"  # a branch, a tag or a commit; the first line printed names the commit
REPO = Path("/tmp/tunnel-taught")  # outside the output folder, which keeps only what is made here
OUT = Path("/kaggle/working/designer")
# The newest versions on 6 December 2026. torch is the one Kaggle brings, and the line below names it.
PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "trackio==0.46.0", "datasets", "accelerate",
            "warp-lang==1.20.0"]

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(REPO)], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True).stdout
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv", *PACKAGES], check=True)
subprocess.run([sys.executable, "-m", "uv", "sync", "--quiet", "--locked", "--no-dev", "--group", "study"], cwd=REPO,
               check=True)
versions = subprocess.run([sys.executable, "-c", "import torch, trl, transformers, peft; print(torch.__version__, "
                           "trl.__version__, transformers.__version__, peft.__version__)"],
                          check=True, capture_output=True, text=True).stdout.split()
print(json.dumps({"revision": REVISION, "commit": commit.strip(), "torch": versions[0], "trl": versions[1],
                  "transformers": versions[2], "peft": versions[3]}), flush=True)
data = next(Path("/kaggle/input").rglob("search-0.jsonl")).parent
OUT.mkdir(parents=True, exist_ok=True)
run = {"cwd": REPO, "check": True, "env": {**os.environ, "TOKENIZERS_PARALLELISM": "false"}}
# Official scores for the drag guesser's held-out shapes, beside the training on the tunnel's card.
shapes = " ".join(str(f) for f in sorted(data.glob("shapes-*.jsonl")))
judging = subprocess.Popen(f"cat {shapes} | {sys.executable} -m uv run --quiet --locked --no-dev --group study python "
                           f"scripts/school_data.py official --limit 240 --device cuda:1 > {OUT}/official-mixed.jsonl",
                           shell=True, cwd=REPO)
subprocess.run([sys.executable, "school/train_designer.py", "--data", str(data), "--out", str(OUT)], **run)
attempts = OUT / "attempts"
attempts.mkdir(exist_ok=True)
for model, name in (("LiquidAI/LFM3-1.7B", "lfm3-1.7b"), (OUT / "sft-model", "lfm3-1.7b-sft"),
                    (OUT / "model", "lfm3-1.7b-grpo")):
    with (attempts / f"{name}.jsonl").open("w") as lines:
        subprocess.run([sys.executable, "school/sit_exam.py", str(model), name, "--attempts", "10"], stdout=lines,
                       **run)
judging.wait()
trackio = Path.home() / ".cache" / "huggingface" / "trackio"
if trackio.exists():
    shutil.copytree(trackio, OUT / "trackio", dirs_exist_ok=True)
for file in sorted(OUT.rglob("*.jsonl")):
    print(file.relative_to(OUT), sum(1 for _ in file.open()), flush=True)
