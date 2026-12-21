# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The exam: a designer gets the paper, a fixed number of practice runs and one official score.

A designer is anything that answers the paper with an outline: a language model behind an API, an optimiser,
a person. All of them go through `sit`, so nobody gets more runs or more information than anybody else.
An attempt has two halves, `practise` and `score`. They may run on two machines, and then `replay` stands
between them. The rules are entries 9, 15 and 16 of DECISIONS.md."""
from collections.abc import Callable
from dataclasses import asdict, dataclass
from functools import cache
from math import inf
from statistics import mean, median

from . import judge, tasks
from .geometry import Polygon
from .tasks import Task

BUDGET = 8  # practice runs per attempt


@dataclass(frozen=True)
class Turn:
    """One exchange: what the designer answered and what the exam told it."""

    reply: str
    points: Polygon | None  # the outline read from the reply, None if there was none
    result: dict | None  # the practice judge's result for that outline
    feedback: str


# A designer sees the task, the paper and the turns so far, and answers in the paper's format.
# Language models read the paper; optimisers read the task, which holds the same facts as numbers.
Designer = Callable[[Task, str, list[Turn]], str]


def paper(task: Task, budget: int = BUDGET) -> str:
    """The task and the rules of the exam, as every designer reads them."""
    return "\n".join([
        tasks.describe(task),
        f"You have {budget} tunnel runs. After each answer you are told the drag of that outline.",
        "An answer that breaks a rule is refused and costs no run.",
        "A run in which the flow becomes unstable gives no drag and still costs a run.",
        "Your outline with the lowest drag counts. A finer tunnel measures it again for the final score.",
    ])


def feedback(result: dict | None, runs_left: int) -> str:
    """What a designer is told after an answer."""
    if result is None:
        return f"No outline found. Answer with JSON only, in this form: {tasks.ANSWER_FORMAT}. Runs left: {runs_left}."
    if result.get("unstable"):
        return f"No drag: {result['error']}. That cost a run. Runs left: {runs_left}."
    if not result["ok"]:
        return f"Refused: {result['error']} That cost no run. Runs left: {runs_left}."
    return (f"Drag {result['drag']:.4f}, area {result['area']:.3f}, length {result['length']:.2f}. "
            f"Runs left: {runs_left}.")


@cache
def bare_cargo(task: Task, device: str | None, cells: int) -> float:
    """Official drag of the cargo alone: the number every design of this task is compared with."""
    bare = judge.official(task, [None], device, cells)[0]
    if not bare["ok"]:
        # Nobody can be scored on such a task. That is a fault of the task and not of an attempt, so it
        # ends the run and no attempt is booked as lost for it.
        raise RuntimeError(f"the official judge gives the bare cargo of this task no drag: {bare['error']}")
    return bare["drag"]


def went_through_the_tunnel(result: dict | None) -> bool:
    """Whether an answer used a run. A run that became unstable did: its outline broke no rule of the paper,
    and while such answers were free, a designer could send any number of them (entry 16)."""
    return bool(result and (result["ok"] or result.get("unstable")))


def practise(
    task: Task,
    designer: Designer,
    budget: int = BUDGET,
    device: str | None = None,
    turns: list[Turn] | None = None,
) -> dict:
    """The first half of an attempt. The designer answers until its runs are used up; answers that are
    refused before the tunnel are free, but there are at most twice as many answers as runs.

    `turns` is an empty list of the caller's to gather the turns in. If the designer fails in the middle,
    `practise` ends with its error and that list still holds what was answered until then."""
    text = paper(task, budget)
    turns = [] if turns is None else turns
    if turns:  # turns of an earlier attempt would be counted, and could even be scored, as this one's
        raise ValueError(f"the list for the turns must be empty, and it holds {len(turns)}")
    runs = 0
    while runs < budget and len(turns) < 2 * budget:
        reply = designer(task, text, turns)
        points = tasks.read_answer(reply)
        result = judge.practice(task, [points], device)[0] if points is not None else None
        runs += went_through_the_tunnel(result)
        turns.append(Turn(reply, points, result, feedback(result, budget - runs)))
    return {"runs": runs, "answers": len(turns), "turns": [asdict(turn) for turn in turns]}


# The official judge for one outline, None for the bare cargo: `judge.official` here, or the official desk.
Measure = Callable[[Polygon | None], dict]


def score(
    task: Task,
    practised: dict,
    device: str | None = None,
    official_cells: int = judge.OFFICIAL_CELLS,
    measure: Measure | None = None,
) -> dict:
    """The second half: the best practice run of `practise` is scored by the official judge.

    `measure` puts the official judge somewhere else, such as the official desk (`entry.desk`). Without it
    the judge runs here, on `device` with `official_cells`."""
    counted = [turn for turn in practised["turns"] if turn["result"] and turn["result"]["ok"]]
    if not counted:
        return {"ok": False, "error": "no valid outline", "judge": judge.VERSION, **practised}
    best = min(counted, key=lambda turn: turn["result"]["drag"])
    if measure is None:
        official = judge.official(task, [best["points"]], device, official_cells)[0]
    else:
        official = measure(best["points"])
    kept = {"points": best["points"], "practice_drag": best["result"]["drag"]}
    if not official["ok"]:
        # The finer tunnel can lose a flow that the practice run got through, and its grid positions can
        # disagree about a body. Then the attempt has no score, and its line keeps what the judge said.
        return {**official, **kept, "judge": judge.VERSION, **practised}
    return {"ok": True, **kept, "drag": official["drag"], "spread": official["spread"],
            "bare_drag": bare_cargo(task, device, official_cells) if measure is None else measure(None)["drag"],
            "judge": judge.VERSION, **practised}


def sit(
    task: Task,
    designer: Designer,
    budget: int = BUDGET,
    device: str | None = None,
    official_cells: int = judge.OFFICIAL_CELLS,
    turns: list[Turn] | None = None,
) -> dict:
    """One attempt: `practise`, then `score`."""
    return score(task, practise(task, designer, budget, device, turns), device, official_cells)


def replay(task: Task, practised: dict, budget: int = BUDGET, device: str | None = None) -> dict:
    """The practice half of an attempt that was sat on another machine, run again here from its replies
    alone. Returns what `practise` finds here, for `score`.

    The feedback is all a designer learns in the exam. So the attempt stands only if this machine tells
    the designer word for word what the other one told it, from the first answer to the last. Anything
    else is a ValueError that names the first difference: an attempt with other feedback was another exam.

    `device` should be the kind the attempt was sat on. Two processors gave the same drag to the last
    digit; a processor and a graphics card differ in the fifth decimal for some shapes (entry 15)."""
    there = practised["turns"]
    turns: list[Turn] = []

    def confirm_last() -> None:
        told, tells = there[len(turns) - 1]["feedback"], turns[-1].feedback
        if told != tells:
            raise ValueError(f"answer {len(turns)} was told {told!r} there and is told {tells!r} here")

    def played_back(_task: Task, _paper: str, so_far: list[Turn]) -> str:  # `so_far` is `turns`
        # Each answer is confirmed before the next reply is played. A difference can change how many
        # answers the attempt takes, and the error has to name the difference, not what follows from it.
        if so_far:
            confirm_last()
        if len(so_far) == len(there):
            raise ValueError(f"the record ends after {len(there)} answers, and here the attempt is not over")
        return there[len(so_far)]["reply"]

    again = practise(task, played_back, budget, device, turns)
    if turns:
        confirm_last()
    if again["answers"] < len(there):
        raise ValueError(f"the record holds {len(there)} answers, and here the attempt is over after "
                         f"{again['answers']}")
    return again


def first_run(record: dict) -> float:
    """Practice drag of the first answer that counted in a record of `sit`."""
    return next(turn["result"]["drag"] for turn in record["turns"] if turn["result"] and turn["result"]["ok"])


def finished_runs(record: dict) -> list[tuple[int, list]]:
    """The runs of a record of `sit` whose flow the sitting's practice judge finished, with their turn."""
    return [(turn, step["points"]) for turn, step in enumerate(record.get("turns") or [])
            if step.get("points") and (step.get("result") or {}).get("ok")]


def against_bare(records: list[dict], measured: dict[tuple[int, int], dict]) -> dict:
    """The columns of one designer that look at every run and not only the counted one.

    `measured` holds the lines of `scripts/runs_against_bare.py` for this designer and task by (attempt,
    turn). `worse_runs` of `measured_runs` is how many of the runs the official judge scored had more drag
    than the bare cargo. `gap_kept` and `gap_all` are the median of official / practice - 1, both judges
    of today on the same outline (entry 10 calls it "official against practice"): over the outlines the
    designer kept, and over all its runs. A negative gap is an outline the official judge finds better.
    A designer none of whose runs was measured gets no columns: an entry of the open board comes without
    them, and a card has to measure it first. One measured in part is an error, because its share would
    stand for runs that were left out."""
    runs = [(record["attempt"], turn) for record in records for turn, _ in finished_runs(record)]
    there = [run for run in runs if run in measured]
    if not there:
        return {}
    if len(there) < len(runs):
        raise ValueError(f"{len(runs) - len(there)} of {len(runs)} runs are not measured")
    scored = [measured[run] for run in runs if measured[run]["ok"]]
    row = {"measured_runs": len(scored), "worse_runs": sum(line["worse"] for line in scored)}
    # One kept run per attempt: the one `score` chose, the first of the lowest practice drag. A designer that
    # answered its best outline again must not count that attempt twice.
    def practice_drag(run: tuple[int, list], turns: list[dict]) -> float:
        return turns[run[0]]["result"]["drag"]

    kept = {(record["attempt"], min(finished_runs(record), key=lambda run: practice_drag(run, record["turns"]))[0])
            for record in records if record["ok"]}
    gaps = {run: measured[run]["drag"] / measured[run]["practice_again"] - 1 for run in runs
            if measured[run]["ok"] and measured[run].get("practice_again")}
    if any(run in kept for run in gaps):
        row |= {"gap_kept": median(gap for run, gap in gaps.items() if run in kept),
                "gap_all": median(gaps.values())}
    return row


def board(attempts: dict[str, list[dict]]) -> list[dict]:
    """One row per designer from its records of `sit` at one task, lowest median drag first.

    `saved` is the share of the bare cargo's drag a design removed, negative for a design that made things
    worse. `first_run` and `best_run` are practice drags: of the first answer that counted, made before any
    drag had come back, and of the best answer of the attempt. The gap between them is what the runs were worth to the
    designer, or for a blind search plain luck. `refused` is the number of answers per attempt that cost no
    run: no outline or a broken rule, and under judge 1 also a practice run that became unstable. Designers
    without a scored attempt come last."""
    rows = []
    for name, records in attempts.items():
        scored = [record for record in records if record["ok"]]
        row = {"designer": name, "attempts": len(records), "scored": len(scored),
               "refused": mean(record["answers"] - record["runs"] for record in records)}
        if scored:
            drags = sorted(record["drag"] for record in scored)
            row |= {"best": drags[0], "median": median(drags), "worst": drags[-1],
                    "saved": median(1 - record["drag"] / record["bare_drag"] for record in scored),
                    "first_run": median(first_run(record) for record in scored),
                    "best_run": median(record["practice_drag"] for record in scored)}
        rows.append(row)
    return sorted(rows, key=lambda row: row.get("median", inf))
