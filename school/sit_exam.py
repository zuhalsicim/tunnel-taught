# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The trained designer sits the exam: the practice half of each attempt, as one JSON line.

  python school/sit_exam.py designer/model lfm3-1.7b-grpo --where Colab > attempts/lfm3-1.7b-grpo.jsonl

The lines are those of kaggle/attempt.py, so scripts/score_exam.py runs every attempt again at home from its
replies alone and scores it with the official judge, as for every other designer that sat elsewhere.
"""
import argparse
import json
import platform
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
import torch
import transformers
import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "school")]
from designer import designer, load  # noqa: E402

from tunnel_taught import exam, judge  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("model", help="folder or Hub name of the model")
    parser.add_argument("name", help="the designer's name on the board")
    parser.add_argument("--attempts", type=int, default=10)
    parser.add_argument("--first", type=int, default=0, help="the first attempt's number")
    parser.add_argument("--dtype", default="bfloat16")
    parser.add_argument("--lm", default="cuda:0")
    parser.add_argument("--tunnel", default="cuda:0")
    parser.add_argument("--where", required=True, help="the machine, as the board names it")
    args = parser.parse_args()
    model, tokenizer = load(args.model, getattr(torch, args.dtype), args.lm)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True)
    for number in range(args.first, args.first + args.attempts):
        sitter = designer(model, tokenizer, seed=number)
        thinking = 0.0

        def timed(task: Task, paper: str, turns: list[exam.Turn], sitter=sitter) -> str:
            global thinking
            start = time.perf_counter()
            try:
                return sitter(task, paper, turns)
            finally:
                thinking += time.perf_counter() - start

        turns: list[exam.Turn] = []
        try:
            outcome = exam.practise(Task(), timed, device=args.tunnel, turns=turns)
        except Exception as error:  # noqa: BLE001  the line names it, and the board counts the attempt as lost
            outcome = {"ok": False, "error": f"{type(error).__name__}: {error}",
                       "unfinished": [asdict(turn) for turn in turns]}
        # Home replays on a card of its own; which card of this machine ran the tunnel does not matter.
        on_card = args.tunnel.startswith("cuda")
        sat = {"where": args.where, "device": "cuda" if on_card else "cpu",
               "card": torch.cuda.get_device_name(args.tunnel) if on_card else None,
               # The card the language model answered on. On ROCm, PyTorch names AMD cards "cuda" as well,
               # and torch.version.hip says which stack it is.
               "lm_card": torch.cuda.get_device_name(args.lm) if args.lm.startswith("cuda") else None,
               "hip": torch.version.hip,
               "model": args.model, "commit": commit.stdout.strip(), "judge": judge.VERSION,
               "thinking_seconds": round(thinking, 1), "python": platform.python_version(), "numpy": np.__version__,
               "warp": wp.__version__, "torch": torch.__version__, "transformers": transformers.__version__}
        print(json.dumps({"designer": args.name, "task": 0, "attempt": number, "sat": sat, **outcome}), flush=True)
