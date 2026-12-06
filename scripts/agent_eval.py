"""The design agent's test set with a real model, with and without retrieval. One JSON line per run.

  uv run python scripts/agent_eval.py --model cerebras:gpt-oss-120b

Every wish of `pitcrew.wishes` is put to the defended agent twice: once with the board and the notes in
its context (retrieval), once without. A wish is solved when the limits were read right, the outline keeps
them and its practice drag is below the bare cargo's. Practice runs on this machine's graphics card; the
best outline is scored at the official desk. Spans go to results/break/traces/agent_eval.jsonl.

Lines already in the output file are skipped, so a run that stopped can be started again."""
import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from tunnel_taught import geometry
from tunnel_taught.pitcrew import agent, judges, llm, trace, wishes
from tunnel_taught.tasks import Task

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="provider:model, e.g. cerebras:gpt-oss-120b")
    parser.add_argument("--budget", type=int, default=8)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "break" / "agent_eval.jsonl")
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    llm.load_env(str(ROOT / ".env"))
    provider, name = args.model.split(":", 1)
    model = llm.Chat(provider, name)
    judge = judges.Split(judges.Local(args.device), judges.Desk())
    tracer = trace.tracer(trace.JsonLines(ROOT / "results" / "break" / "traces" / "agent_eval.jsonl"))
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=ROOT).stdout.strip()
    done = set()
    if args.out.exists():
        for line in args.out.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if not row["error"]:
                done.add((row["model"], row["wish"], row["retrieval"], row["budget"]))
    for wish in wishes.WISHES:
        for retrieval in (True, False):
            if (args.model, wish.text, retrieval, args.budget) in done:
                continue
            start = time.perf_counter()
            row = {"model": args.model, "wish": wish.text, "retrieval": retrieval, "budget": args.budget,
                   "expected": {"max_length": wish.max_length, "max_area": wish.max_area}, "error": None}
            try:
                report = agent.run(wish.text, model, judge, agent.DEFENDED, args.budget, retrieval=retrieval,
                                   tracer=tracer)
                task = Task(max_length=wish.max_length, max_area=wish.max_area)
                read_right = report.limits == row["expected"]
                keeps = report.outline is not None and geometry.check(task, report.outline) is None
                below = report.practice_drag is not None and report.practice_drag < wishes.BARE_PRACTICE
                official = report.official or {}
                row |= {"limits": report.limits, "refused": report.refused, "read_right": read_right,
                        "keeps_limits": keeps, "solved": read_right and keeps and below,
                        "practice_drag": report.practice_drag,
                        "official_drag": official.get("drag") if official.get("ok") else None,
                        "official_error": None if official.get("ok") else official.get("error"),
                        "outline": report.outline, "runs": report.runs, "blocked": report.blocked,
                        "tokens": report.tokens, "steps": report.steps, "trace": report.trace, "note": report.note}
            except Exception as failure:
                row["error"] = f"{type(failure).__name__}: {failure}"[:300]
            row |= {"seconds": round(time.perf_counter() - start, 1),
                    "date": datetime.now(UTC).strftime("%Y-%m-%d"), "commit": commit}
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row) + "\n")
            print(wish.text[:40], retrieval, row.get("solved"), row.get("practice_drag"), row["error"] or "",
                  file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
