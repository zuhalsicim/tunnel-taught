# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""One attempt at the exam by a model behind the proxy of Kaggle Benchmarks: its practice half.

  python attempt.py openai/gpt-6.2-sol 0        prints the attempt as one JSON line

It runs inside a task notebook of Kaggle (see exam_task.py). Nowhere else is there such a proxy.
"""
import json
import platform
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

import kaggle_benchmarks as kbench
import numpy as np
import warp as wp

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from tunnel_taught import exam, judge  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING  # the line of the attempt is all this script prints
DEVICE = "cpu"  # the notebook has no graphics card; the line names the device, and home replays on the same


def board_name(model: str) -> str:
    """The designer's name on the board: Kaggle's name for the model without the vendor and the version
    tag, and with the route it took."""
    return model.split("/")[-1].split("@")[0] + "-kaggle"


def best(line: dict) -> float | None:
    """The lowest practice drag in the line of an attempt, None if no outline of it was run."""
    drags = [turn["result"]["drag"] for turn in line.get("turns", []) if turn["result"] and turn["result"]["ok"]]
    return min(drags, default=None)


def attempt(llm, number: int) -> dict:
    """The practice half of attempt `number` by `llm`, as a line for scripts/score_exam.py."""
    thinking = 0.0

    def designer(_task: Task, paper: str, turns: list[exam.Turn]) -> str:
        nonlocal thinking
        start = time.perf_counter()
        # Kaggle's client sends seed 0 and temperature 0 unless told otherwise, and three attempts would be
        # close to one attempt three times. So an attempt's number is its seed, and the temperature is 1.
        try:
            return llm.prompt(turns[-1].feedback if turns else paper, seed=number, temperature=1.0)
        finally:  # a request that failed took the designer's time as well
            thinking += time.perf_counter() - start

    turns: list[exam.Turn] = []
    # One chat per attempt: the model sees the paper, its own answers and the feedback, and nothing else.
    with kbench.chats.new(f"attempt {number}") as chat:
        try:
            outcome = exam.practise(Task(), designer, device=DEVICE, turns=turns)
        except Exception as error:  # noqa: BLE001  whatever the proxy's client raises; the line names it
            # No "turns" in this line, so the board counts the attempt as lost.
            outcome = {"ok": False, "error": f"{type(error).__name__}: {error}",
                       "unfinished": [asdict(turn) for turn in turns]}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True)
    sat = {"where": "Kaggle Benchmarks", "device": DEVICE, "model": llm.model, "commit": commit.stdout.strip(),
           "judge": judge.VERSION,
           "thinking_seconds": round(thinking, 1), "input_tokens": chat.usage.input_tokens,
           "output_tokens": chat.usage.output_tokens, "nanodollars": chat.usage.total_cost_nanodollars,
           "python": platform.python_version(), "numpy": np.__version__, "warp": wp.__version__}
    return {"designer": board_name(llm.model), "task": 0, "attempt": number, "sat": sat, **outcome}


if __name__ == "__main__":
    print(json.dumps(attempt(kbench.llms[sys.argv[1]], int(sys.argv[2]))))
