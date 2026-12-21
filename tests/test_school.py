# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The school's shared rules: its tasks never include the exam's, its answers read back exactly, its reward
is the board's "saved", and its picture is the body."""
import json

import numpy as np
import pytest

from tunnel_taught import designers, exam, geometry, school, shapes, tasks
from tunnel_taught.tasks import Task


def test_the_training_tasks_are_drawn_again_alike_and_never_hold_the_exams_task() -> None:
    drawn = school.training_tasks(200)
    assert drawn == school.training_tasks(200)
    assert Task() not in drawn
    # The rule has work to do: the same seed draws the exam's task among its first 200 draws.
    rng = np.random.default_rng(school.TRAINING_SEED)
    assert Task() in [tasks.sample(rng) for _ in range(200)]



def test_without_the_lone_cargo_no_training_task_shares_the_exams_cargo_at_any_reynolds_number() -> None:
    fair = school.training_tasks(200, lone_cargo=False)
    assert fair == school.training_tasks(200, lone_cargo=False)
    assert all(len(task.cargos) > 1 for task in fair)
    # Every task drawn with the lone cargo allowed that has more than one cargo is drawn here too, in order.
    allowed = [task for task in school.training_tasks(600) if len(task.cargos) > 1]
    assert fair == allowed[:200]
    # Entry 20's draw held the exam's task at other Reynolds numbers; this one cannot.
    assert any(task.cargos == Task().cargos for task in school.training_tasks(64))
@pytest.mark.parametrize("seed", range(20))
def test_an_answer_of_the_school_reads_back_as_the_outline_it_carries(seed: int) -> None:
    rng = np.random.default_rng(seed)
    task = school.training_tasks(seed + 1)[seed]
    points = school.outline(rng.uniform(*shapes.bounds(task.x_min, task.x_max)), task)
    assert len(points) == school.VERTICES
    assert all(round(v, school.DECIMALS) == v for point in points for v in point)
    assert tasks.read_answer(school.answer(points)) == points


def test_the_school_shows_a_model_the_chat_every_language_model_on_the_board_saw() -> None:
    seen = []

    class Endpoint:
        def __init__(self, request, timeout):
            seen.append(json.loads(request.data)["messages"])

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            return b'{"choices": [{"message": {"content": "ok"}}]}'

    turns = [exam.Turn("first", None, None, "No outline found."), exam.Turn("", None, None, "Refused: no.")]
    original = designers.STAY.open
    designers.STAY.open = Endpoint
    try:
        designers.chat_model("http://x", "m", "k")(Task(), "the paper", turns)
    finally:
        designers.STAY.open = original
    assert seen == [school.conversation("the paper", ["first", ""], ["No outline found.", "Refused: no."])]


def test_the_reward_is_the_share_of_drag_saved_and_answers_without_a_drag_earn_less_than_any_design() -> None:
    assert school.reward({"ok": True, "drag": 1.2}, 1.5) == pytest.approx(0.2)
    assert school.reward({"ok": True, "drag": 1.5}, 1.5) == 0.0
    no_drag = [school.reward(None, 1.5), school.reward({"ok": False, "error": "x"}, 1.5),
               school.reward({"ok": False, "unstable": True, "error": "x"}, 1.5)]
    assert max(no_drag) < 0
    assert school.reward(None, 1.5) < school.reward({"ok": False, "error": "x"}, 1.5)


def test_the_picture_is_the_body_and_the_bare_cargo_fills_a_circle_of_its_area() -> None:
    bare = school.picture(None)
    assert bare.shape == (64, 192)
    assert bare.sum() == pytest.approx(np.pi / 4 * school.PIXELS**2, rel=0.05)
    assert (bare == bare[::-1]).all()  # the cargo sits on the middle line
    points = [[-1.0, -1.0], [3.0, -1.0], [3.0, 1.0], [-1.0, 1.0]]
    box = school.picture(points)
    assert box.sum() == 4 * 2 * school.PIXELS**2
    cx = school.PICTURE_X[0] + (np.arange(192) + 0.5) / school.PIXELS
    cy = school.PICTURE_Y[1] - (np.arange(64) + 0.5) / school.PIXELS
    assert (box == geometry.inside(Task(), points, *np.meshgrid(cx, cy))).all()
