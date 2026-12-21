# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The school: what the trained designer and the drag guesser share with the rest of the repository.

Both learn from the tunnel and from nothing else. The designer is a small language model that answers the
exam paper; the guesser is a small picture model that tells the practice drag of an outline before the
tunnel has run. Neither may ever see the task of the exam while it learns, so the tasks it learns on are
drawn here with a seed of their own and the exam's task is left out. Entry 20 of DECISIONS.md has the
reasons, and the measurements that came out of it.

Nothing here needs a graphics card or a deep learning library: the training scripts in school/ import it,
and so do the tests."""
import json
from collections.abc import Sequence

import numpy as np

from . import geometry, shapes, tasks
from .geometry import Polygon
from .tasks import Task

# The exam draws its tasks with seed 2026 (scripts/run_exam.py). The school draws with another one.
TRAINING_SEED = 7
# Outlines the designer learns to write: few vertices and two decimals keep an answer near 300 tokens.
# The tunnel of the practice judge has 12 cells per diameter, so a hundredth is an eighth of a cell.
VERTICES = 24
DECIMALS = 2
# What an answer earns in reinforcement learning when it brings no drag back. A design that saves nothing
# earns 0, the best designs of the exam about 0.27 (entry 12). A shape that runs earns less than a refused
# one only with more than 1.5 times the bare cargo's drag, and less than no outline with more than twice it;
# entry 20 was trained with these values.
NO_OUTLINE = -1.0
REFUSED = -0.5
UNSTABLE = -0.5


def training_tasks(count: int, seed: int = TRAINING_SEED, lone_cargo: bool = True) -> list[Task]:
    """`count` tasks drawn the way the exam draws them, never the exam's own task (the standard tunnel).

    With `lone_cargo=False` no task has the exam's cargo either: the lone circle at the origin is left out at
    every Reynolds number and with every limit, so each task carries two or three cargos. Entry 20 learned
    with the lone cargo allowed, and seven of its tasks were the exam's task at Reynolds 50 or 75; entry 32
    learned without it."""
    rng = np.random.default_rng(seed)
    drawn: list[Task] = []
    while len(drawn) < count:
        task = tasks.sample(rng)
        if task != Task() and (lone_cargo or task.cargos != Task().cargos):
            drawn.append(task)
    return drawn


def outline(params: Sequence[float], task: Task) -> Polygon:
    """An outline of the shape family as the designer writes it: VERTICES points, DECIMALS decimals."""
    points = shapes.outline(np.asarray(params, dtype=float), task.y_max, VERTICES)
    return [[round(x, DECIMALS), round(y, DECIMALS)] for x, y in points]


def answer(points: Polygon) -> str:
    """The reply that carries an outline, in the form the paper asks for and with nothing around it."""
    return json.dumps({"points": points}, separators=(",", ":"))


def conversation(paper: str, replies: Sequence[str], feedbacks: Sequence[str]) -> list[dict[str, str]]:
    """The chat a designer sees: the paper, then each of its answers and what the exam said back. This is
    what every language model on the board was shown (`designers.chat_model`)."""
    messages = [{"role": "user", "content": paper}]
    for reply, said in zip(replies, feedbacks, strict=True):
        # Some endpoints refuse an empty assistant message.
        messages.append({"role": "assistant", "content": reply or "(no answer)"})
        messages.append({"role": "user", "content": said})
    return messages


def reward(result: dict | None, bare_drag: float | None) -> float:
    """What one answer earns: the share of the bare cargo's drag that it removed, both measured by the same
    judge. That is the number the board reports as "saved". The school trains on the practice judge alone;
    `environment` also gives it under the official judge, to evaluate with. `bare_drag` is needed only for
    an answer that ran."""
    if result is None:
        return NO_OUTLINE
    if result.get("unstable"):
        return UNSTABLE
    if not result["ok"]:
        return REFUSED
    return 1.0 - result["drag"] / bare_drag


# The picture the drag guesser reads: the build box of the standard tunnel, PIXELS per cargo diameter.
PICTURE_X = (-3.0, 9.0)
PICTURE_Y = (-2.0, 2.0)
PIXELS = 16


def picture(points: Polygon | None, task: Task | None = None) -> np.ndarray:
    """The body as a black and white picture, rows from the top: 1 where a pixel's centre is in the outline
    or the cargo. The browser draws the same picture with the same rule (web/src/school.ts)."""
    task = task or Task()
    columns = round((PICTURE_X[1] - PICTURE_X[0]) * PIXELS)
    rows = round((PICTURE_Y[1] - PICTURE_Y[0]) * PIXELS)
    px = PICTURE_X[0] + (np.arange(columns) + 0.5) / PIXELS
    py = PICTURE_Y[1] - (np.arange(rows) + 0.5) / PIXELS
    return geometry.inside(task, points, *np.meshgrid(px, py)).astype(np.uint8)
