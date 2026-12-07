"""Clones the repository at REVISION and runs kaggle/school_2.py for one student (entry 32 of DECISIONS.md).

  kaggle kernels push -p kaggle/school-2-qwen --accelerator NvidiaTeslaT4
"""
import subprocess
import sys

REVISION = "school-2"  # a branch, a tag or a commit; kaggle/school_2.py prints the commit
ARGS = ["qwen", "--hours", "6"]
REPO = "/tmp/tunnel-taught"  # outside /kaggle/working, which keeps only what the run makes

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", REPO], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
subprocess.run([sys.executable, "kaggle/school_2.py", *ARGS], cwd=REPO, check=True)
