# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The numbers of entries 20 and 32, from the run's files: the stages on held-out tasks, the reinforced stage's
reward over its steps, and the rows of the exam.

  python school/report.py > results/school/designer/report.json
  python school/report.py --run results/school/fair/lfm3 --name lfm3-1.7b --suffix -fair --no-lone-cargo \
      --against lfm3-1.7b > results/school/fair/lfm3/report.json

With --against, the stages taught on the tasks without the exam's cargo are set beside the same stages of the
row named there, which learned with it (entry 20): the head start, measured.
"""
import argparse
import json
import sys
from dataclasses import replace
from itertools import product
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import school  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

BLOCK = 20  # steps of the reward curve averaged together


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def drags(name: str) -> tuple[list[float], int, float | None]:
    """The official scores of a row's scored attempts, lowest first; how many attempts it had; the bare drag."""
    sat = lines(ROOT / "results" / "exam" / f"{name}.jsonl")
    scored = [line for line in sat if line.get("ok")]
    return sorted(line["drag"] for line in scored), len(sat), next((line["bare_drag"] for line in scored), None)


def below(lower: list[float], upper: list[float]) -> float | None:
    """Of all pairs of one attempt from each row, the share in which the first row's attempt is lower."""
    return round(mean(a < b for a, b in product(lower, upper)), 3) if lower and upper else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, default=ROOT / "results" / "school" / "designer")
    parser.add_argument("--name", default="lfm3-1.7b", help="the base model's row")
    parser.add_argument("--suffix", default="", help="between the row's name and its stage")
    parser.add_argument("--no-lone-cargo", dest="lone_cargo", action="store_false")
    parser.add_argument("--against", help="a base row whose -sft and -grpo stages learned with the exam's cargo")
    args = parser.parse_args()
    names = {"base": args.name, "sft": f"{args.name}{args.suffix}-sft", "grpo": f"{args.name}{args.suffix}-grpo"}
    stages = lines(args.run / "stages.jsonl")
    steps = [row for row in json.loads((args.run / "history.json").read_text(encoding="utf-8"))["grpo"]
             if "reward" in row]
    half = len(steps) // 2
    exam = {stage: drags(name) for stage, name in names.items()}
    bare = next((b for _, _, b in exam.values() if b), None)
    scored = {stage: [line for line in lines(ROOT / "results" / "exam" / f"{name}.jsonl") if line.get("ok")]
              for stage, name in names.items()}
    trained = school.training_tasks(64, lone_cargo=args.lone_cargo)
    report = {
        "rows": names,
        "held_out_tasks": {row["stage"]: {k: v for k, v in row.items() if k != "stage"}
                           for row in stages if "check" not in row},
        "official_against_practice": {row["stage"]: {k: v for k, v in row.items() if k not in ("stage", "check")}
                                      for row in stages if row.get("check") == "official"},
        "reward": {"steps": len(steps),
                   "first_half": round(mean(r["reward"] for r in steps[:half]), 4) if half else None,
                   "second_half": round(mean(r["reward"] for r in steps[half:]), 4) if steps else None,
                   "blocks": [round(mean(r["reward"] for r in steps[i:i + BLOCK]), 4)
                              for i in range(0, len(steps), BLOCK)]},
        "exam": {stage: {"scored": len(d), "of": of, "best": round(d[0], 4) if d else None,
                         "median": round(median(d), 4) if d else None, "worst": round(d[-1], 4) if d else None,
                         "saved_median": round(1 - median(d) / bare, 4) if d and bare else None}
                 for stage, (d, of, _) in exam.items()},
        # The official score of an attempt's final shape against what the practice judge said of it, in percent.
        "exam_official_against_practice_percent": {
            stage: round(mean(100 * (line["drag"] / line["practice_drag"] - 1) for line in lines_), 2)
            for stage, lines_ in scored.items() if lines_},
        # Training tasks that are the exam's own task at another Reynolds number: its nearest neighbours.
        "exam_task_at_other_reynolds": sorted(task.reynolds for task in trained
                                              if replace(task, reynolds=Task().reynolds) == Task()),
        "training_tasks_with_the_exams_cargo": sum(task.cargos == Task().cargos for task in trained),
        "grpo_below_sft_pairs": below(exam["grpo"][0], exam["sft"][0]),
    }
    if args.against:
        head_start = {stage: f"{args.against}-{stage}" for stage in ("sft", "grpo")}
        report["head_start"] = {
            stage: {
                "row": row,
                "median": round(median(other), 4) if other else None,
                "fair_median": report["exam"][stage]["median"],
                "fair_below_pairs": below(exam[stage][0], other),
            }
            for stage, row in head_start.items()
            for other in (drags(row)[0],)
        }
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
