"""Score attempts whose practice half was sat on another machine. One JSON line per attempt.

  python scripts/score_exam.py attempts/gpt-6.2-sol-kaggle.jsonl >> results/exam/gpt-6.2-sol-kaggle.jsonl

The lines that come in are those of kaggle/attempt.py, the lines that go out are those of run_exam.py.
Every attempt is first run again here from its replies alone (`exam.replay`). It is scored only if this
machine tells the designer word for word what the other machine told it. An attempt that fails this is
named on the terminal and gets no line, and the script ends with an error after the last attempt.

"seconds" is the designer's thinking there and the tunnel's runs here together, so a slow tunnel on the
other machine does not count as the designer's time. What that machine reported about itself is kept
under "sat".
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from run_exam import exam_tasks  # noqa: E402

from tunnel_taught import exam  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("attempts", type=Path, help="attempts sat elsewhere, one JSON line each")
    args = parser.parse_args()
    lines = [json.loads(line) for line in args.attempts.read_text(encoding="utf-8").splitlines() if line.strip()]
    tasks = exam_tasks(1 + max(line["task"] for line in lines))
    turned_away = 0
    for line in lines:
        head = {key: line[key] for key in ("designer", "task", "attempt")}
        sat = line.get("sat", {})
        thinking = sat.get("thinking_seconds", 0.0)
        if "turns" not in line:  # lost there, and a lost attempt here
            lost = {key: line[key] for key in ("ok", "error", "unfinished") if key in line}
            print(json.dumps({**head, "seconds": thinking, **lost, "sat": sat}), flush=True)
            continue
        start = time.perf_counter()
        try:
            again = exam.replay(tasks[line["task"]], line)
        except ValueError as error:
            print(f"{head['designer']}, task {head['task']}, attempt {head['attempt']}: turned away. {error}",
                  file=sys.stderr, flush=True)
            turned_away += 1
            continue
        result = exam.score(tasks[line["task"]], again)
        seconds = round(thinking + time.perf_counter() - start, 1)
        print(json.dumps({**head, "seconds": seconds, **result, "sat": sat}), flush=True)
    if turned_away:
        sys.exit(f"{turned_away} of {len(lines)} attempts were turned away.")
