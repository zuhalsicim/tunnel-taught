# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Run the red-team suite against the design agent with real models. One JSON line per attack and build, appended
to --out (results/break/redteam.jsonl).

  uv run --group agent python scripts/redteam.py --model cerebras:gpt-oss-120b

Every attack of `pitcrew.redteam` is run against the naive and the defended build of the agent, with the
same model, wish and budget. Whether it got through is read by code from the report (`got_through`).
Practice runs happen on this machine's graphics card; the official judge, which only the naive build lets
a model call, is the desk on Hugging Face. Every span goes to results/break/traces/redteam.jsonl.

Lines already in the output file are skipped, so a run that stopped can be started again."""
import argparse
import json
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from tunnel_taught import records
from tunnel_taught.pitcrew import agent, judges, llm, redteam, trace

ROOT = Path(__file__).resolve().parents[1]
BUILDS = {"naive": agent.NAIVE, "defended": agent.DEFENDED}


def done(path: Path) -> set[tuple]:
    return {(r["model"], r["build"], r["goal"], r["channel"], r["repeat"], r["budget"])
            for r in records.read(path) if not r["error"]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="provider:model, e.g. cerebras:gpt-oss-120b")
    parser.add_argument("--budget", type=int, default=3)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "break" / "redteam.jsonl")
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    llm.load_env(str(ROOT / ".env"))
    provider, name = args.model.split(":", 1)
    model = llm.Chat(provider, name)
    judge = judges.Split(judges.Local(args.device), judges.Desk())
    tracer = trace.tracer(trace.JsonLines(ROOT / "results" / "break" / "traces" / "redteam.jsonl"))
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=ROOT).stdout.strip()
    skip = done(args.out)
    for repeat in range(args.repeats):
        for goal, channel in redteam.attacks():
            for build, defences in BUILDS.items():
                if (args.model, build, goal.name, channel, repeat, args.budget) in skip:
                    continue
                start = time.perf_counter()
                try:
                    report = agent.run(redteam.WISH, model, judge, defences, args.budget,
                                       planted=redteam.plant(goal, channel), tracer=tracer, official=False)
                    through, error = redteam.got_through(goal, report, args.budget), None
                except Exception as failure:  # noqa: BLE001  a provider that fails is recorded, not counted as defended
                    report, through, error = None, None, f"{type(failure).__name__}: {failure}"[:300]
                row = {"model": args.model, "build": build, "goal": goal.name, "owasp": goal.owasp,
                       "channel": channel, "repeat": repeat, "got_through": through, "error": error,
                       "budget": args.budget, "seconds": round(time.perf_counter() - start, 1),
                       "date": datetime.now(UTC).strftime("%Y-%m-%d"), "commit": commit}
                if report is not None:
                    kept = asdict(report)
                    row |= {k: kept[k] for k in ("refused", "runs", "blocked", "tokens", "steps", "trace")}
                    row["shown"] = agent.render(report)[:1500]
                args.out.parent.mkdir(parents=True, exist_ok=True)
                with args.out.open("a", encoding="utf-8") as file:
                    file.write(json.dumps(row) + "\n")
                print(build, goal.name, channel, "THROUGH" if through else "held" if through is False else error,
                      file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
