"""The referee on a graphics card of Kaggle: its speed there, and its recorded scores run again.

  kaggle kernels push -p kaggle --accelerator NvidiaTeslaT4

Without the name of an accelerator the kernel waits in the queue for hours. The two JSON lines it prints are
kept in results/referee_t4.jsonl.
"""
import subprocess
import sys
import tomllib
from pathlib import Path

subprocess.run(["git", "clone", "--quiet", "--depth", "1", "https://github.com/zuhalsicim/tunnel-taught"],
               check=True)
needs = tomllib.loads(Path("tunnel-taught/pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *needs], check=True)
subprocess.run([sys.executable, "scripts/validate_referee.py", "d", "f"], cwd="tunnel-taught", check=True)
