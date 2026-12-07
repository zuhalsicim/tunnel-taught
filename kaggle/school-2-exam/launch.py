"""Clones the repository at REVISION and runs kaggle/school_2_exam.py (entry 32 of DECISIONS.md) on the output of
the kernel zuhalsicim/tunnel-taught-school-2, which kernel-metadata.json names as its input.

  kaggle kernels push -p kaggle/school-2-exam --accelerator NvidiaTeslaT4
"""
import subprocess
import sys

REVISION = "school-2-run"  # a branch, a tag or a commit; kaggle/school_2_exam.py prints the commit
ARGS = ["--attempts", "10"]
REPO = "/tmp/tunnel-taught"  # outside /kaggle/working, which keeps only what the run makes

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", REPO], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
subprocess.run([sys.executable, "kaggle/school_2_exam.py", *ARGS], cwd=REPO, check=True)
