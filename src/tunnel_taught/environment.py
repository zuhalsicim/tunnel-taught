# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The exam as an environment for reinforcement learning: the prompt, the parser and the reward, and no
trainer in sight.

A trainer needs three things from an environment: prompts to sample answers for, a way to read an answer,
and a number for each answer. All three already exist in the exam, so this module only puts them in a form
that trainers take:

- A prompt is the exam paper as a one-message chat, exactly what every language model on the board was
  shown first (`school.conversation`).
- An answer is read by `tasks.read_answer`, the exam's own parser.
- The reward is the share of the bare cargo's drag that an outline removed, the number the board calls
  "saved" (`school.reward`), with its fixed penalties for an answer that cannot be read or is refused.

There are two judges to reward with. The practice judge is quick and is what the exam lets a designer search
with, so it is the one to train on. It can be gamed: a long enough search on its coarse grid finds shapes
that it likes better than the official judge does (entries 10 and 16 of DECISIONS.md measure how much). The
official judge runs every shape at four grid positions on a finer grid; it is what ranks the board, so it is
the one to evaluate with, and the gap between the two on a trained model's answers is the check for a model
that learned the grid instead of the air. Entry 36 of DECISIONS.md has the reasons for this layout.

Tasks travel through a trainer's dataset as JSON text (`encode`, `decode`): a dataset column holds plain
values, and a Task has tuples and None in it.

  from tunnel_taught import environment

  rows = environment.rows(64)                                  # prompts for training, never the exam's task
  reward = environment.reward_function("practice", device="cuda:0")
  reward(completions=[answer], task=[rows[0]["task"]])         # what a GRPO trainer calls
"""
import json
import threading
from collections.abc import Callable, Sequence
from dataclasses import asdict
from functools import cache

from . import exam, judge, school, tasks
from .tasks import Task

PRACTICE, OFFICIAL = "practice", "official"
JUDGES = (PRACTICE, OFFICIAL)
# One run of the tunnel at a time per process. The tunnel records its steps as a Warp graph, and Warp refuses a
# second recording while one is in progress; a trainer that scores rollouts on several threads (verifiers does)
# would otherwise lose rewards to that error. A batch is already one run for all its shapes, so little is lost.
TUNNEL = threading.Lock()


def encode(task: Task) -> str:
    """A task as JSON text, for a dataset column."""
    return json.dumps(asdict(task), separators=(",", ":"))


def decode(text: str) -> Task:
    """The task that `encode` wrote. JSON has no tuples, and a Task is hashable only with them."""
    fields = json.loads(text)
    fields["cargos"] = tuple(tuple(cargo) for cargo in fields["cargos"])
    return Task(**fields)


def prompt(task: Task) -> list[dict[str, str]]:
    """The paper as the first message of a chat. The paper names the exam's eight runs: a model trained here
    reads the same words it will read when it sits the exam."""
    return school.conversation(exam.paper(task), [], [])


def rows(count: int, seed: int = school.TRAINING_SEED) -> list[dict[str, object]]:
    """`count` training prompts, drawn like the exam's tasks and never the exam's own (`school.training_tasks`).
    Each row is a chat prompt and its task, the two columns a GRPO trainer passes on to the reward."""
    return [{"prompt": prompt(task), "task": encode(task)} for task in school.training_tasks(count, seed)]


def exam_rows() -> list[dict[str, object]]:
    """The exam's own task, to evaluate on: the task of the board."""
    return [{"prompt": prompt(Task()), "task": encode(Task())}]


@cache
def bare_drag(task: Task, judge_name: str, device: str | None) -> float:
    """Drag of the cargo alone under one judge: what a design of the task is compared with. Each judge is
    compared with itself; the official one is the number the board divides by (`exam.bare_cargo`)."""
    with TUNNEL:
        if judge_name == OFFICIAL:
            return exam.bare_cargo(task, device, judge.OFFICIAL_CELLS)
        bare = judge.practice(task, [None], device)[0]
    if not bare["ok"]:
        raise RuntimeError(f"the practice judge gives the bare cargo of this task no drag: {bare['error']}")
    return bare["drag"]


def judged(
    task: Task, texts: Sequence[str], judge_name: str = PRACTICE, device: str | None = None,
    bare: float | None = None,
) -> list[dict]:
    """Every answer read and run, in one batch through the tunnel, with its reward. Answers without an
    outline never reach the tunnel. `bare` is the bare cargo's drag if the caller already has it."""
    if judge_name not in JUDGES:
        raise ValueError(f"the judge is one of {JUDGES}, not {judge_name!r}")
    outlines = [tasks.read_answer(text) for text in texts]
    runnable = [k for k, points in enumerate(outlines) if points is not None]
    shapes = [outlines[k] for k in runnable]
    with TUNNEL:
        if not runnable:
            results = []
        elif judge_name == PRACTICE:
            results = judge.practice(task, shapes, device)
        else:
            results = judge.official(task, shapes, device, judge.OFFICIAL_CELLS)
    results = dict(zip(runnable, results, strict=True))
    # The bare cargo is run only if a design is compared with it: under the official judge it costs as much
    # as four designs, and a batch of answers that all failed needs no comparison.
    if bare is None and any(result["ok"] for result in results.values()):
        bare = bare_drag(task, judge_name, device)
    return [{"points": points, "result": results.get(k), "reward": school.reward(results.get(k), bare)}
            for k, points in enumerate(outlines)]


def text_of(completion: str | list[dict[str, str]]) -> str:
    """The answer in a completion: plain text, or the last message of a chat."""
    if isinstance(completion, str):
        return completion
    if not completion:
        return ""
    content = completion[-1].get("content")
    return content if isinstance(content, str) else ""


def reward_function(judge_name: str = PRACTICE, device: str | None = None) -> Callable[..., list[float]]:
    """A reward function in the form TRL's GRPOTrainer calls: completions, and every other column of the
    dataset by name. Answers of one task go through the tunnel together, so a group of samples for one prompt
    is one batch on the card."""
    if judge_name not in JUDGES:
        raise ValueError(f"the judge is one of {JUDGES}, not {judge_name!r}")

    def reward(completions: list, task: list[str], **_) -> list[float]:
        out = [0.0] * len(completions)
        for code in dict.fromkeys(task):  # each task once, in the order it first comes
            mine = [k for k, other in enumerate(task) if other == code]
            for k, row in zip(mine, judged(decode(code), [text_of(completions[k]) for k in mine], judge_name,
                                           device), strict=True):
                out[k] = row["reward"]
        return out

    # A trainer logs each reward under its function's name.
    reward.__name__ = f"tunnel_{judge_name}"
    return reward
