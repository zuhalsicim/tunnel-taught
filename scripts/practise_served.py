# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The practice half of attempts by a model that this run serves itself, on a rented card elsewhere. One JSON
line per attempt, for scripts/score_exam.py at home.

  python scripts/practise_served.py http://127.0.0.1:8000 Qwen/Qwen4-35B-A3B-FP8 qwen4-35b-a3b-fp8-colab 0 3

arguments: address of the OpenAI-style endpoint, the model's name there, the row's name, first attempt, number
of attempts.

Some models have open weights and no free endpoint (DECISIONS.md, entry 28). On a card of a notebook (Colab,
Kaggle) vLLM serves the model, and this script lets it sit as the hosted models sit: the paper and the feedback
go through `designers.chat_model`, with the model's own default sampling. The card holds the model, so the
practice runs go to the processor, as on Kaggle's proxy route (entry 15): home runs every attempt again from
its replies on a processor and scores it only if what it would have told the model is what the model was told.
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
import warp as wp

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from tunnel_taught import designers, exam, judge  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING  # the lines of the attempts are all this script prints on stdout
DEVICE = "cpu"
WAIT = 3600.0  # seconds for one reply: the model thinks as long as it likes, and nobody else waits for the card


def attempt(url: str, model: str, name: str, number: int, sat: dict) -> dict:
    chat = designers.chat_model(f"{url}/v1/chat/completions", model, "none", timeout=WAIT)
    thinking = 0.0

    def designer(task: Task, paper: str, turns: list[exam.Turn]) -> str:
        nonlocal thinking
        start = time.perf_counter()
        try:
            return chat(task, paper, turns)
        finally:  # a reply that failed took the designer's time as well
            thinking += time.perf_counter() - start
            print(f"{name} {number}, answer {len(turns) + 1}: {time.perf_counter() - start:.0f} s", file=sys.stderr,
                  flush=True)

    turns: list[exam.Turn] = []
    try:
        outcome = exam.practise(Task(), designer, device=DEVICE, turns=turns)
    except (OSError, KeyError, ValueError) as error:  # as in scripts/run_exam.py: the line names it
        outcome = {"ok": False, "error": f"{type(error).__name__}: {error}",
                   "unfinished": [asdict(turn) for turn in turns]}
    return {"designer": name, "task": 0, "attempt": number,
            "sat": sat | {"thinking_seconds": round(thinking, 1)}, **outcome}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url")
    parser.add_argument("model")
    parser.add_argument("name")
    parser.add_argument("first", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("--where", default="a notebook", help="where the card stands, for the line")
    args = parser.parse_args()
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True)
    cards = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                           text=True).stdout.split("\n")
    served = subprocess.run([sys.executable, "-c", "import vllm; print(vllm.__version__)"], capture_output=True,
                            text=True).stdout.strip()
    sat = {"where": args.where, "device": DEVICE, "model": args.model, "served_by": f"vLLM {served}",
           "cards": [card for card in cards if card], "commit": commit.stdout.strip(), "judge": judge.VERSION,
           "python": platform.python_version(), "numpy": np.__version__, "warp": wp.__version__}
    for number in range(args.first, args.first + args.count):
        print(json.dumps(attempt(args.url.rstrip("/"), args.model, args.name, number, sat)), flush=True)
