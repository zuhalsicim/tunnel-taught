# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The two long studies on a graphics card of Kaggle: the grid study of entry 8 and the long search of entry 10.

  kaggle kernels push -p kaggle/studies --accelerator NvidiaTeslaT4
  kaggle kernels output zuhalsicim/tunnel-taught-studies -p <a folder>

Together they are about 2,500 runs of the tunnel, twelve of them at 48 cells per diameter. A laptop card that
is shared with other work needs hours for that, a T4 less than one. The kernel leaves three files that belong
in results/ under the same names. The first line it prints names the commit that ran.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

# A branch, a tag or a commit. The commit fixes the rest: the judge, and through uv.lock every package.
REVISION = "main"
REPO = "tunnel-taught"
OUT = Path.cwd()  # what lies here when the kernel ends is its output

clone = Path(tempfile.mkdtemp()) / REPO
subprocess.run(["git", "clone", "--quiet", f"https://github.com/zuhalsicim/{REPO}", str(clone)], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=clone, check=True)
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=clone, check=True, capture_output=True, text=True).stdout
print(json.dumps({"check": "what ran", "revision": REVISION, "commit": commit.strip()}), flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv"], check=True)


def study(script: str, *arguments: str, into: str, read: str | None = None) -> None:
    """One script of the repository, with the versions of uv.lock, its output into a file of the kernel."""
    command = [sys.executable, "-m", "uv", "run", "--quiet", "--locked", "--no-dev", "--group", "study",
               "python", f"scripts/{script}", *arguments]
    with (OUT / into).open("w", encoding="utf-8") as output:
        subprocess.run(command, cwd=clone, check=True, stdout=output,
                       stdin=(OUT / read).open(encoding="utf-8") if read else None)
    print(json.dumps({"written": into, "lines": len((OUT / into).read_text(encoding="utf-8").splitlines())}),
          flush=True)


study("judge_study.py", into="judge_study.jsonl")
study("winners_curse.py", "search", into="winners_curse_search.jsonl")
study("winners_curse.py", "rescore", into="winners_curse.json", read="winners_curse_search.jsonl")
