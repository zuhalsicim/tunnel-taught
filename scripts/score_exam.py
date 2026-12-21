# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Score attempts whose practice half was sat on another machine. One JSON line per attempt.

  python scripts/score_exam.py attempts/gpt-6.2-sol-kaggle.jsonl >> results/exam/gpt-6.2-sol-kaggle.jsonl

The lines that come in are those of kaggle/attempt.py, the lines that go out are those of run_exam.py.
Every attempt is first run again here from its replies alone (`exam.replay`), on the kind of device it
was sat on. It is scored only if this machine tells the designer word for word what the other machine
told it. An attempt that fails this is named on the terminal and becomes a lost attempt: its line says
where the two machines differ and keeps the turns as they were sat there under "unfinished". The
official score is then measured on this machine's default device, as for every other route.

A practice run takes about a minute on a processor, so the attempts of a file are run again side by
side, one core each. Their official scores follow one at a time: side by side on one graphics card
they stretch each other's seconds, and the seconds are part of the line.

"seconds" is the designer's thinking there and the official runs here together. The practice runs are
in neither: they were the other machine's time, and their replay is this script's. What that machine
reported about itself is kept under "sat", and with it the drag it measured for each answer: the turns
of a scored line hold this machine's numbers, and the feedback compares them only to the digits a
designer is told.
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from run_exam import exam_tasks  # noqa: E402

from tunnel_taught import exam, judge  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402


def confirm(task: Task, line: dict) -> dict | str:
    """The practice half of one attempt as this machine runs it, or the sentence that says where it differs."""
    try:  # the lines of the first run do not name their device; it was a processor
        return exam.replay(task, line, device=line.get("sat", {}).get("device", "cpu"))
    except ValueError as error:
        return str(error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("attempts", type=Path, help="attempts sat elsewhere, one JSON line each")
    args = parser.parse_args()
    lines = [json.loads(line) for line in args.attempts.read_text(encoding="utf-8").splitlines() if line.strip()]
    tasks = exam_tasks(1 + max((line["task"] for line in lines), default=0))  # an empty file is no error
    whole = [line for line in lines if "turns" in line]
    # Two judges tell a designer different drags for the same outline, so the replay would turn every such
    # attempt away for a reason that is not its own. Lines without the entry were sat under judge 1.
    elsewhen = sum(line.get("sat", {}).get("judge", 1) != judge.VERSION for line in whole)
    if elsewhen:
        sys.exit(f"{elsewhen} of these attempts were sat under another judge than this one, judge {judge.VERSION}. "
                 "Score them at the commit their lines name under sat.")
    with ProcessPoolExecutor() as pool:
        replays = iter(list(pool.map(confirm, [tasks[line["task"]] for line in whole], whole)))
    for line in lines:
        head = {key: line[key] for key in ("designer", "task", "attempt")}
        sat = line.get("sat", {})
        thinking = sat.get("thinking_seconds", 0.0)
        if "turns" not in line:  # lost there, and a lost attempt here
            lost = {key: line[key] for key in ("ok", "error", "unfinished") if key in line}
            print(json.dumps({**head, "seconds": thinking, **lost, "sat": sat}), flush=True)
            continue
        again = next(replays)
        if isinstance(again, str):
            print(f"{head['designer']}, task {head['task']}, attempt {head['attempt']}: turned away. {again}",
                  file=sys.stderr, flush=True)
            lost = {"ok": False, "error": f"not confirmed at home: {again}", "unfinished": line["turns"]}
            print(json.dumps({**head, "seconds": thinking, **lost, "sat": sat}), flush=True)
            continue
        start = time.perf_counter()
        result = exam.score(tasks[line["task"]], again)
        seconds = round(thinking + time.perf_counter() - start, 1)
        there = [turn["result"]["drag"] if turn["result"] and turn["result"]["ok"] else None for turn in line["turns"]]
        print(json.dumps({**head, "seconds": seconds, **result, "sat": {**sat, "drags": there}}), flush=True)
