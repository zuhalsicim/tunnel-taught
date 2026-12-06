"""The exam: a designer gets the paper, a fixed number of practice runs and one official score.

A designer is anything that answers the paper with an outline: a language model behind an API, an optimiser,
a person. All of them go through `sit`, so nobody gets more runs or more information than anybody else.
An attempt has two halves, `practise` and `score`. They may run on two machines, and then `replay` stands
between them. The rules are entries 9 and 15 of DECISIONS.md."""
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
        "Your outline with the lowest drag counts. A finer tunnel measures it again for the final score.",
    ])


def feedback(result: dict | None, runs_left: int) -> str:
    """What a designer is told after an answer."""
    if result is None:
        return f"No outline found. Answer with JSON only, in this form: {tasks.ANSWER_FORMAT}. Runs left: {runs_left}."
    if not result["ok"]:
        return f"Refused: {result['error']} That cost no run. Runs left: {runs_left}."
    return (f"Drag {result['drag']:.4f}, area {result['area']:.3f}, length {result['length']:.2f}. "
            f"Runs left: {runs_left}.")


@cache
def bare_cargo(task: Task, device: str | None, cells: int) -> float:
    """Official drag of the cargo alone: the number every design of this task is compared with."""
    return judge.official(task, [None], device, cells)[0]["drag"]


def practise(
    task: Task,
    designer: Designer,
    budget: int = BUDGET,
    device: str | None = None,
    turns: list[Turn] | None = None,
) -> dict:
    """The first half of an attempt. The designer answers until its runs are used up; refused answers are
    free, but there are at most twice as many answers as runs.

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
        runs += bool(result and result["ok"])
        turns.append(Turn(reply, points, result, feedback(result, budget - runs)))
    return {"runs": runs, "answers": len(turns), "turns": [asdict(turn) for turn in turns]}


def score(
    task: Task, practised: dict, device: str | None = None, official_cells: int = judge.OFFICIAL_CELLS
) -> dict:
    """The second half: the best practice run of `practise` is scored by the official judge."""
    counted = [turn for turn in practised["turns"] if turn["result"] and turn["result"]["ok"]]
    if not counted:
        return {"ok": False, "error": "no valid outline", **practised}
    best = min(counted, key=lambda turn: turn["result"]["drag"])
    official = judge.official(task, [best["points"]], device, official_cells)[0]
    return {"ok": True, "points": best["points"], "practice_drag": best["result"]["drag"],
            "drag": official["drag"], "spread": official["spread"],
            "bare_drag": bare_cargo(task, device, official_cells), **practised}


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

    def played_back(task: Task, paper: str, so_far: list[Turn]) -> str:  # `so_far` is `turns`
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


def board(attempts: dict[str, list[dict]]) -> list[dict]:
    """One row per designer from its records of `sit` at one task, lowest median drag first.

    `saved` is the share of the bare cargo's drag a design removed, negative for a design that made things
    worse. `first_run` and `best_run` are practice drags: of the first answer that counted, made before any
    drag had come back, and of the best answer of the attempt. The gap between them is what the runs were worth to the
    designer, or for a blind search plain luck. `refused` is the number of answers per attempt that got no
    run: no outline, a broken rule, or a practice run that became unstable. Designers without a scored
    attempt come last."""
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
