# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The exam as a task of Kaggle Benchmarks, for the models Kaggle lends to a task notebook.

A notebook made at kaggle.com/benchmarks/tasks/new reaches about forty hosted models through a proxy of
Kaggle's, inside a free daily allowance. An ordinary notebook has no such proxy. A new version of the task
notebook has it, also when Kaggle's command line pushes it: `kaggle kernels pull -m` fetches the metadata
that marks the notebook as a task, and `kaggle kernels push` sends the next version with it. Its first cell
is these three lines:

    !git clone --quiet https://github.com/zuhalsicim/tunnel-taught /tmp/tunnel-taught
    !pip install --quiet warp-lang
    %run -i /tmp/tunnel-taught/kaggle/exam_task.py

That defines the task `streamline_the_cargo`, which Kaggle can run for any model on a board of its own, and
`sitting`, which gathers attempts for the board of this repository:

    sitting(["openai/gpt-6.2-sol", "xai/grok-4.7"], attempts=3)

The notebook has four processor cores and no graphics card. A practice run takes a minute and a half there,
and the official judge would take most of an hour. So only the practice half of an attempt is sat on Kaggle
(attempt.py). The lines land in attempts/ in the notebook's output, one file per designer, and
scripts/score_exam.py runs each attempt again at home before it scores it. For that reason it does not
matter which versions of Python and of the packages Kaggle happens to have: an attempt counts only if the
tunnel at home agrees with everything the designer was told.
"""
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path

import kaggle_benchmarks as kbench

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]
from attempt import attempt, best, board_name  # noqa: E402

from tunnel_taught import judge  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402


@cache
def bare_cargo() -> float:
    """Practice drag of the cargo alone, on this machine."""
    return judge.practice(Task(), [None], "cpu")[0]["drag"]


@kbench.task(
    name="Streamline the cargo",
    description="Eight runs in a wind tunnel to find an outline of low drag around a round cargo, with the "
                "measured drag as the only feedback. The score is the share of the bare cargo's drag that the "
                "best outline removed.",
)
def streamline_the_cargo(llm) -> float:
    drag = best(attempt(llm, 0))
    kbench.assertions.assert_true(drag is not None, "The model gave at least one outline that the tunnel ran.")
    return 0.0 if drag is None else 1 - drag / bare_cargo()


def sitting(models: list[str], attempts: int, first: int = 0, folder: str = "attempts") -> None:
    """Attempts `first` to `first + attempts - 1` of every model: one round of all models after the other,
    as many attempts at a time as the machine has cores, each in a process of its own."""
    Path(folder).mkdir(exist_ok=True)
    writing = threading.Lock()

    def one(job: tuple[int, str]) -> None:
        number, model = job
        done = subprocess.run([sys.executable, str(HERE / "attempt.py"), model, str(number)],
                              capture_output=True, text=True)
        if done.returncode:  # the process ended without a line of its own; this one says why
            line = json.dumps({"designer": board_name(model), "task": 0, "attempt": number, "ok": False,
                               "error": done.stderr.strip()[-300:], "sat": {"model": model}})
        else:
            line = done.stdout.strip().splitlines()[-1]
        record = json.loads(line)
        drag = best(record)
        with writing:
            with (Path(folder) / f"{board_name(model)}.jsonl").open("a", encoding="utf-8") as file:
                file.write(line + "\n")
            outcome = record.get("error", "no outline") if drag is None else f"best practice drag {drag:.4f}"
            print(model, number, outcome, flush=True)

    jobs = [(number, model) for number in range(first, first + attempts) for model in models]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        list(pool.map(one, jobs))
