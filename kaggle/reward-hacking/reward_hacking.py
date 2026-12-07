"""Entry 34 on Kaggle's two T4 cards: scripts/reward_hacking.py, one arm on each card, then each arm's
checkpoints through the official judge and the 48-cell reference on its own card.

  kaggle kernels push -p kaggle/reward-hacking --accelerator NvidiaTeslaT4

The files land in reward_hacking/ of the kernel's output and are kept in results/reward_hacking/.
"""
import json
import subprocess
import sys
from pathlib import Path

REVISION = "e550d8efc2cc36ccf1b34e3d3580fe1f8ab19b7c"  # the commit that wrote entry 34 before any run
REPO = Path("/tmp/tunnel-taught")  # outside the output folder, which keeps only what is made here
OUT = Path("/kaggle/working/reward_hacking")

subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(REPO)], check=True)
subprocess.run(["git", "checkout", "--quiet", REVISION], cwd=REPO, check=True)
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True).stdout
print(json.dumps({"revision": REVISION, "commit": commit.strip()}), flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv"], check=True)
subprocess.run([sys.executable, "-m", "uv", "sync", "--quiet", "--locked", "--no-dev"], cwd=REPO, check=True)
OUT.mkdir(parents=True, exist_ok=True)
RUN = " ".join([sys.executable, "-m", "uv", "run", "--quiet", "--locked", "--no-dev", "python",
                "scripts/reward_hacking.py"])


def card(number: int, arm: str) -> str:
    """The shell line for one card: one arm's training, then its checkpoints through the fine judges."""
    device = f"--device cuda:{number}"
    return (f"{RUN} train --arm {arm} {device} > {OUT}/train-{arm}.jsonl"
            f" && {RUN} rescore {device} < {OUT}/train-{arm}.jsonl > {OUT}/rescore-{arm}.jsonl")


jobs = [subprocess.Popen(card(number, arm), shell=True, cwd=REPO) for number, arm in ((0, "four"), (1, "single"))]
codes = [job.wait() for job in jobs]
for file in sorted(OUT.glob("*.jsonl")):
    print(file.name, sum(1 for _ in file.open()), flush=True)
if not any(codes):
    subprocess.run(f"cat {OUT}/rescore-*.jsonl | {RUN} table > {OUT}/table.md", shell=True, cwd=REPO)
    print((OUT / "table.md").read_text(), flush=True)
if any(codes):
    sys.exit(f"exit codes {codes}")
