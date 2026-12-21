# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The counted outline of every scored attempt, measured again by the official judge as it is now.

  python scripts/rescore_exam.py >> results/exam_rescored.jsonl

The first sitting was sat and scored before the judge saw walls thinner than a cell and before its average
ended between two steps (DECISIONS.md, entry 16). The lines in results/exam stay as they were written. This
script writes one line per scored attempt with what the judge of this commit says about the same outline, and
the board reads those numbers in place of the old official ones. "practice_again" is the practice judge's
drag for that outline today, for the page, whose tunnel is the practice judge; null if the run did not
finish. What the designer was told in its attempt stays in its own line. An attempt whose line already names
this judge, in results/exam or in the output so far, is not measured again, so a run that broke off can go on.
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
OUTPUT = ROOT / "results/exam_rescored.jsonl"
BATCH = 16  # outlines in one run of the official judge: what a laptop card of 4 GB holds at 24 cells


def key(line: dict) -> tuple[str, int, int]:
    return line["designer"], line["task"], line["attempt"]


if __name__ == "__main__":
    files = sorted((ROOT / "results/exam").glob("*.jsonl"))
    lines = [json.loads(line) for file in files for line in file.read_text(encoding="utf-8").splitlines()]
    written = OUTPUT.read_text(encoding="utf-8").splitlines() if OUTPUT.exists() else []
    done = {key(line) for line in map(json.loads, written) if line["judge"] == judge.VERSION}
    waiting = [line for line in lines
               if line.get("ok") and line.get("judge", 1) != judge.VERSION and key(line) not in done]
    tasks = exam_tasks(1 + max((line["task"] for line in waiting), default=0))
    for number, task in enumerate(tasks):
        outlines = [line for line in waiting if line["task"] == number]
        for first in range(0, len(outlines), BATCH):
            batch = outlines[first:first + BATCH]
            shapes = [line["points"] for line in batch]
            bare = exam.bare_cargo(task, None, judge.OFFICIAL_CELLS)
            scores = zip(batch, judge.official(task, shapes), judge.practice(task, shapes), strict=True)
            for line, result, quick in scores:
                head = {name: line[name] for name in ("designer", "task", "attempt")} | {"judge": judge.VERSION}
                measured = {name: result[name] for name in ("ok", "error", "drag", "spread", "drag_by_position")
                            if name in result}
                print(json.dumps(head | measured | ({"bare_drag": bare} if result["ok"] else {})
                                 | {"practice_again": quick.get("drag")}), flush=True)
