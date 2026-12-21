# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The referee on a graphics card of Kaggle: its speed there, and its recorded scores run again.

  kaggle kernels push -p kaggle --accelerator NvidiaTeslaT4

Without the name of an accelerator the kernel waits in the queue for hours. The three JSON lines it prints are
kept in results/referee_t4.jsonl: the commit that ran, the speed, the scores. The run reports and does not
pass or fail: how far two cards may differ is not known before they are compared, so the largest difference
is a number in the last line and not a verdict.
"""
import json
import subprocess
import sys

# A branch, a tag or a commit. The first line printed names the commit it turned out to be. The commit fixes the
# rest: the code, the recorded scores it is held against, and through uv.lock the version of every package.
REVISION = "main"
REPO = "tunnel-taught"

subprocess.run(["git", "clone", "--quiet", f"https://github.com/zuhalsicim/{REPO}"], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True).stdout
print(json.dumps({"check": "what ran", "revision": REVISION, "commit": commit.strip()}), flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv"], check=True)
# --locked: the versions in uv.lock, or no run at all.
subprocess.run([sys.executable, "-m", "uv", "run", "--quiet", "--locked", "--no-dev",
                "python", "scripts/validate_referee.py", "d", "f"], cwd=REPO, check=True)
