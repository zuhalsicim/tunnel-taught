"""The school's data on Kaggle's two T4 cards: scripts/school_data.py, half of it on each card.

  kaggle kernels push -p kaggle/school-data --accelerator NvidiaTeslaT4

The files land in school/ of the kernel's output, one per card and kind, and are kept in results/school/.
"""
import json
import subprocess
import sys
from pathlib import Path

REVISION = "teach"  # a branch, a tag or a commit; the first line printed names the commit
REPO = Path("/tmp/tunnel-taught")  # outside the output folder, which keeps only what is made here
OUT = Path("/kaggle/working/school")

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(REPO)], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True).stdout
print(json.dumps({"revision": REVISION, "commit": commit.strip()}), flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv"], check=True)
subprocess.run([sys.executable, "-m", "uv", "sync", "--quiet", "--locked", "--no-dev", "--group", "study"], cwd=REPO,
               check=True)
OUT.mkdir(parents=True, exist_ok=True)
RUN = [sys.executable, "-m", "uv", "run", "--quiet", "--locked", "--no-dev", "--group", "study", "python",
       "scripts/school_data.py"]


def card(number: int) -> str:
    """The shell line for one card: its half of the search, then its half of the shapes, then the official
    scores of its held-out shapes."""
    device = f"--device cuda:{number}"
    run = " ".join(RUN)
    return (f"{run} search --first {32 * number} --count 32 {device} > {OUT}/search-{number}.jsonl"
            f" && {run} shapes --part {number} --parts 2 {device} > {OUT}/shapes-{number}.jsonl"
            f" && {run} official --limit 100 {device} < {OUT}/shapes-{number}.jsonl > {OUT}/official-{number}.jsonl")


jobs = [subprocess.Popen(card(number), shell=True, cwd=REPO) for number in (0, 1)]
codes = [job.wait() for job in jobs]
for file in sorted(OUT.glob("*.jsonl")):
    print(file.name, sum(1 for _ in file.open()), flush=True)
if any(codes):
    sys.exit(f"exit codes {codes}")
