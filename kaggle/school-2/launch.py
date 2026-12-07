"""Clones the repository at REVISION and runs kaggle/school_2.py (entry 32 of DECISIONS.md).

  kaggle kernels push -p kaggle/school-2 --accelerator NvidiaTeslaT4
"""
import subprocess
import sys

REVISION = "school-2-run"  # a branch, a tag or a commit; kaggle/school_2.py prints the commit
ARGS = ["qwen", "--hours", "0.15", "--sft-steps", "12", "--steps", "2", "--attempts", "1", "--sit", "grpo"]
REPO = "/tmp/tunnel-taught"  # outside /kaggle/working, which keeps only what the run makes

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", REPO], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
subprocess.run([sys.executable, "kaggle/school_2.py", *ARGS], cwd=REPO, check=True)
