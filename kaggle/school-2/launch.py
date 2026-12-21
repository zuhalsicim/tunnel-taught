# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Clones the repository at REVISION and runs entry 32's school 2 (DECISIONS.md) on Kaggle's two T4 cards:
LFM3-1.7B learns on the first card (kaggle/school_2.py) while Qwen3.5-4B, taught in version 5 of this kernel,
sits its exam on the second (kaggle/school_2_exam.py, adapters from the Hub at a fixed commit).

  kaggle kernels push -p kaggle/school-2 --accelerator NvidiaTeslaT4
"""
import subprocess
import sys

REVISION = "school-2-run"  # a branch, a tag or a commit; both scripts print the commit
REPO = "/tmp/tunnel-taught"  # outside /kaggle/working, which keeps only what the run makes
PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "trackio==0.46.0", "datasets", "accelerate",
            "warp-lang==1.20.0", "cma"]
QWEN = "qwen=ZuhalSicim/tunnel-taught-qwen3.5-designer@9c1622015551246f9dfb262d005b99b186bd7f06"

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", REPO], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *PACKAGES], check=True)  # once, for both
jobs = [subprocess.Popen([sys.executable, "kaggle/school_2.py", "lfm3", "--hours", "9.9", "--steps", "202", "--sit="],
                         cwd=REPO),
        subprocess.Popen([sys.executable, "kaggle/school_2_exam.py", "--card", "1", "--sit", "qwen:base", "qwen:sft",
                          "qwen:grpo", "--hub", QWEN], cwd=REPO)]
codes = [job.wait() for job in jobs]
if any(codes):
    sys.exit(f"exit codes {codes}")
