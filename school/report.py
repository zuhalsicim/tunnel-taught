"""The numbers of entry 20, from the run's files: the stages on held-out tasks, the reinforced stage's reward
over its steps, and the three rows of the exam.

  python school/report.py > results/school/designer/report.json
"""
import json
import sys
from dataclasses import replace
from itertools import product
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "results" / "school" / "designer"
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import school  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

NAMES = {"base": "lfm3-1.7b", "sft": "lfm3-1.7b-sft", "grpo": "lfm3-1.7b-grpo"}
BLOCK = 20  # steps of the reward curve averaged together


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    stages = lines(RUN / "stages.jsonl")
    steps = [row for row in json.loads((RUN / "history.json").read_text(encoding="utf-8"))["grpo"] if "reward" in row]
    half = len(steps) // 2
    sat = {stage: lines(ROOT / "results" / "exam" / f"{name}.jsonl") for stage, name in NAMES.items()}
    exam = {stage: [line for line in attempts if line.get("ok")] for stage, attempts in sat.items()}
    drags = {stage: sorted(line["drag"] for line in scored) for stage, scored in exam.items()}
    # A stage whose attempts all failed has no statistics, and the rest of the report still stands.
    bare = next((line["bare_drag"] for scored in exam.values() for line in scored), None)
    report = {
        "held_out_tasks": {row["stage"]: {k: v for k, v in row.items() if k != "stage"}
                           for row in stages if "check" not in row},
        "official_against_practice": {row["stage"]: {k: v for k, v in row.items() if k not in ("stage", "check")}
                                      for row in stages if row.get("check") == "official"},
        "reward": {"steps": len(steps), "first_half": round(mean(r["reward"] for r in steps[:half]), 4),
                   "second_half": round(mean(r["reward"] for r in steps[half:]), 4),
                   "blocks": [round(mean(r["reward"] for r in steps[i:i + BLOCK]), 4)
                              for i in range(0, len(steps), BLOCK)]},
        "exam": {stage: {"scored": len(d), "of": len(sat[stage]), "best": round(d[0], 4) if d else None,
                         "median": round(median(d), 4) if d else None, "worst": round(d[-1], 4) if d else None,
                         "saved_median": round(1 - median(d) / bare, 4) if d and bare else None}
                 for stage, d in drags.items()},
        # The official score of an attempt's final shape against what the practice judge said of it, in percent.
        "exam_official_against_practice_percent": {
            stage: round(mean(100 * (line["drag"] / line["practice_drag"] - 1) for line in scored), 2)
            for stage, scored in exam.items() if scored},
        # Training tasks that are the exam's own task at another Reynolds number: its nearest neighbours.
        "exam_task_at_other_reynolds": sorted(task.reynolds for task in school.training_tasks(64)
                                              if replace(task, reynolds=Task().reynolds) == Task()),
        # Of all pairs of one supervised and one reinforced attempt, the share in which the reinforced one is lower.
        "grpo_below_sft_pairs": round(mean(g < s for g, s in product(drags["grpo"], drags["sft"])), 3)
        if drags["grpo"] and drags["sft"] else None,
    }
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
