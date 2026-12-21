# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Clones the repository at REVISION and sits LFM3-1.7B's two taught stages of entry 32 (DECISIONS.md), one on
each of Kaggle's T4 cards, from the tar of the kernel zuhalsicim/tunnel-taught-school-2, which
kernel-metadata.json names as its input.

  kaggle kernels push -p kaggle/school-2-exam --accelerator NvidiaTeslaT4
"""
import subprocess
import sys

REVISION = "school-2-run"  # a branch, a tag or a commit; kaggle/school_2_exam.py prints the commit
REPO = "/tmp/tunnel-taught"  # outside /kaggle/working, which keeps only what the run makes
PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "warp-lang==1.20.0", "accelerate"]

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", REPO], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *PACKAGES], check=True)
# Each sitting has an output folder of its own: both unpack the same tar, and one must not read an adapter while
# the other is still writing it.
jobs = [subprocess.Popen([sys.executable, "kaggle/school_2_exam.py", "--card", str(card), "--sit", f"lfm3:{stage}",
                          "--out", f"/kaggle/working/{stage}"], cwd=REPO) for card, stage in enumerate(("sft", "grpo"))]
codes = [job.wait() for job in jobs]
if any(codes):
    sys.exit(f"exit codes {codes}")
