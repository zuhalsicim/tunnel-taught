# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Every outline a designer ran in the exam, measured by the official judge against the bare cargo.

  python scripts/runs_against_bare.py >> results/exam_runs.jsonl

The board keeps the best of eight runs, so it cannot say how often a designer made the cargo worse on the
way there. This script measures every run that finished in the sitting, not only the counted one, with the
official judge of this commit, and writes one line per run. "worse" is true when that outline has more drag
than the cargo alone. "practice_again" is the practice judge of this commit on the same outline, so the gap
between the two judges can be read for every run and not only for the one the designer kept. The practice
drag the designer was told stays in its own line in results/exam; it comes from the judge of the sitting,
so it is not mixed with these.
A run whose line already names this judge is not measured again, so a run of this script that broke off
can go on.
"""
import json
import sys
from pathlib import Path

import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from run_exam import exam_tasks  # noqa: E402

from tunnel_taught import exam, judge  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
OUTPUT = ROOT / "results/exam_runs.jsonl"
BATCH = 16  # outlines in one run of the official judge: what a laptop card of 4 GB holds at 24 cells


if __name__ == "__main__":
    files = sorted((ROOT / "results/exam").glob("*.jsonl"))
    records = [json.loads(line) for file in files for line in file.read_text(encoding="utf-8").splitlines()]
    written = OUTPUT.read_text(encoding="utf-8").splitlines() if OUTPUT.exists() else []
    done = {(line["designer"], line["task"], line["attempt"], line["turn"])
            for line in map(json.loads, written) if line["judge"] == judge.VERSION}
    waiting = [(record, turn, points) for record in records for turn, points in exam.finished_runs(record)
               if (record["designer"], record["task"], record["attempt"], turn) not in done]
    tasks = exam_tasks(1 + max((record["task"] for record, _, _ in waiting), default=0))
    for number, task in enumerate(tasks):
        runs = [run for run in waiting if run[0]["task"] == number]
        bare = exam.bare_cargo(task, None, judge.OFFICIAL_CELLS)
        for first in range(0, len(runs), BATCH):
            batch = runs[first:first + BATCH]
            shapes = [run[2] for run in batch]
            scores = zip(batch, judge.official(task, shapes), judge.practice(task, shapes), strict=True)
            for (record, turn, _), result, quick in scores:
                head = {name: record[name] for name in ("designer", "task", "attempt")}
                measured = {name: result[name] for name in ("ok", "error", "drag", "spread") if name in result}
                worse = {"bare_drag": bare, "worse": result["drag"] > bare} if result["ok"] else {}
                print(json.dumps(head | {"turn": turn, "judge": judge.VERSION} | measured | worse
                                 | {"practice_again": quick.get("drag")}), flush=True)
