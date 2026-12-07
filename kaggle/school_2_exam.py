"""Entry 32's exam on Kaggle's two T4 cards, after the training session: every stage of both students sits.

  python kaggle/school_2_exam.py --attempts 10        (from kaggle/school-2-exam, after the clone)

Ten attempts of every stage do not fit into one twelve-hour session next to the training, so the exam has a
session of its own. Its input is the training session's output: each student's tar with the two adapters.
Each taught model is rebuilt as training built it (school/rebuild_designer.py), in float16 on the card it sits
on. The sittings are shared between the two cards so that both finish at about the same time, and each process
sees only its own card.
"""
import argparse
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path("/kaggle/working")
PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "warp-lang==1.20.0", "accelerate"]
MODELS = {"lfm3": ("LiquidAI/LFM3-1.7B", "lfm3-1.7b"), "qwen": ("Qwen/Qwen3.5-4B", "qwen3.5-4b")}
# (student, stage) per card. A Qwen attempt takes about twice as long as an LFM3 one, so each card holds
# about the same time. LFM3-1.7B sat as it comes in entry 20, at the same revision.
CARDS = [[("qwen", "base"), ("qwen", "sft")], [("qwen", "grpo"), ("lfm3", "sft"), ("lfm3", "grpo")]]


def sittings(number: int, queue: list[tuple[str, str]], attempts: int) -> subprocess.Popen:
    """One shell per card: each taught model is rebuilt, sits, and is deleted, one stage after the other."""
    lines = ["set -e"]
    for student, stage in queue:
        base, name = MODELS[student]
        row = name if stage == "base" else f"{name}-fair-{stage}"
        weights = base
        if stage != "base":
            weights = OUT / "models" / row
            lines.append(f"{sys.executable} school/rebuild_designer.py {base} {OUT / 'taught' / student / 'designer'} "
                         f"{stage} {weights}")
        lines.append(f"{sys.executable} school/sit_exam.py {weights} {row} --attempts {attempts} "
                     f"--where 'Kaggle (NVIDIA T4)' --dtype float16 --lm cuda:0 --tunnel cuda:0 "
                     f"> {OUT / 'attempts' / (row + '.jsonl')}")
        if stage != "base":
            lines.append(f"rm -rf {weights}")  # the output keeps only what leaves the machine
    log = (OUT / f"card-{number}.log").open("w")
    return subprocess.Popen(["bash", "-c", "\n".join(lines)], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                            env={**os.environ, "CUDA_VISIBLE_DEVICES": str(number), "TOKENIZERS_PARALLELISM": "false"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--attempts", type=int, default=10)
    args = parser.parse_args()
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *PACKAGES], check=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True)
    tars = {student: next(Path("/kaggle/input").rglob(f"{student}.tar")) for student in MODELS}
    print(json.dumps({"commit": commit.stdout.strip(), "tars": {k: str(v) for k, v in tars.items()}}), flush=True)
    for student, tar in tars.items():
        with tarfile.open(tar) as packed:
            packed.extractall(OUT / "taught" / student, filter="data")
    (OUT / "attempts").mkdir(exist_ok=True)
    jobs = [sittings(number, queue, args.attempts) for number, queue in enumerate(CARDS)]
    codes = [job.wait() for job in jobs]
    for number in range(len(CARDS)):
        log = (OUT / f"card-{number}.log").read_text(errors="replace").splitlines(keepends=True)
        print("".join(log[-30:]), flush=True)
    if any(codes):
        sys.exit(f"exit codes {codes}")
