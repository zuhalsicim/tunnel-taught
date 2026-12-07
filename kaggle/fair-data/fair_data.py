"""The lessons of entry 32 on Kaggle: the optimiser's search on training tasks that never hold the exam's
cargo, in two halves side by side, one on each card or both on one.

  kaggle kernels push -p kaggle/fair-data --accelerator NvidiaTeslaT4

The files land in fair/ of the kernel's output, one per card, and are kept in results/school/fair/.
"""
import json
import subprocess
import sys
from pathlib import Path

REVISION = "school-2"  # a branch, a tag or a commit; the first line printed names the commit
REPO = Path("/tmp/tunnel-taught")  # outside the output folder, which keeps only what is made here
OUT = Path("/kaggle/working/fair")

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(REPO)], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True).stdout
print(json.dumps({"revision": REVISION, "commit": commit.strip()}), flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv"], check=True)
subprocess.run([sys.executable, "-m", "uv", "sync", "--quiet", "--locked", "--no-dev", "--group", "study"], cwd=REPO,
               check=True)
OUT.mkdir(parents=True, exist_ok=True)
RUN = [sys.executable, "-m", "uv", "run", "--quiet", "--locked", "--no-dev", "--group", "study", "python",
       "scripts/school_data.py", "search", "--no-lone-cargo", "--count", "32"]
# The tunnel is held up by memory bandwidth more than by arithmetic, so one P100 (732 GB/s) does about the work
# of Kaggle's two T4 cards (320 GB/s each).
cards = subprocess.run(["nvidia-smi", "-L"], check=True, capture_output=True, text=True).stdout.splitlines()
print(json.dumps({"cards": cards}), flush=True)
jobs = []
for number in (0, 1):
    with (OUT / f"search-{number}.jsonl").open("w") as out:
        device = f"cuda:{number % len(cards)}"
        jobs.append(subprocess.Popen([*RUN, "--first", str(32 * number), "--device", device], stdout=out, cwd=REPO))
codes = [job.wait() for job in jobs]
for file in sorted(OUT.glob("*.jsonl")):
    print(file.name, sum(1 for _ in file.open()), flush=True)
if any(codes):
    sys.exit(f"exit codes {codes}")
