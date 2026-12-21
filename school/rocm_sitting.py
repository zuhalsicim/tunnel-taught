# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The trained designer sits the exam on an AMD Instinct card: PyTorch on ROCm answers, the tunnel runs on the
machine's processor, because NVIDIA Warp has no ROCm backend.

  python school/rocm_sitting.py --where "AMD Developer Cloud (MI300X)" --out attempts-rocm

The designer is rebuilt from the public adapters as training built it (base, then the supervised adapter merged
in, then the GRPO adapter merged in) and sits as in school/sit_exam.py, so scripts/score_exam.py replays and
scores its lines at home like those of every other sitting. Warp runs a kernel on one processor core, so the ten
attempts sit side by side, one process each, all sharing the one card.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import torch
from peft import PeftModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "school"))
from designer import BASE, load  # noqa: E402

ADAPTERS = "ZuhalSicim/tunnel-taught-lfm3-designer"


def rebuild(out: Path) -> Path:
    """The GRPO model as school/train_designer.py saved it before the exam on NVIDIA."""
    if (out / "config.json").exists():
        return out
    model, tokenizer = load(BASE, torch.bfloat16, "cpu")
    for stage in ("sft-adapter", "grpo-adapter"):
        model = PeftModel.from_pretrained(model, ADAPTERS, subfolder=stage).merge_and_unload()
    model.save_pretrained(out)
    tokenizer.save_pretrained(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--where", required=True, help="the machine, as the board names it")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--name", default="lfm3-1.7b-grpo")
    parser.add_argument("--attempts", type=int, default=10)
    parser.add_argument("--side-by-side", type=int, default=10, help="attempts that sit at the same time")
    args = parser.parse_args()
    if args.side_by_side < 1:
        parser.error("--side-by-side must be at least 1")
    if torch.version.hip is None:
        sys.exit("this PyTorch is not built for ROCm")
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    weights = rebuild(args.out / "model")
    lines = [args.out / f"{args.name}.{number}.jsonl" for number in range(args.attempts)]
    waiting = list(range(args.attempts))
    running: dict[int, subprocess.Popen] = {}
    failed = []
    while waiting or running:
        while waiting and len(running) < args.side_by_side:
            number = waiting.pop(0)
            with lines[number].open("w") as out:
                running[number] = subprocess.Popen(
                    [sys.executable, "school/sit_exam.py", str(weights), args.name, "--attempts", "1",
                     "--first", str(number), "--where", args.where, "--dtype", "bfloat16", "--lm", "cuda:0",
                     "--tunnel", "cpu"], stdout=out, cwd=ROOT)
        number, process = next(iter(running.items()))
        if process.wait():
            failed.append(number)
        del running[number]
    with (args.out / f"{args.name}.jsonl").open("w") as joined:
        for path in lines:
            joined.write(path.read_text())
    if failed:
        sys.exit(f"attempts {failed} stopped with an error")


if __name__ == "__main__":
    main()
