# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The exam paper, the limits of a task and the outline family."""
import numpy as np

from tunnel_taught import geometry, shapes, tasks
from tunnel_taught.tasks import Task

SQUARE = [[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]]


def test_sampled_tasks_can_be_solved_by_the_bare_cargo_or_a_tight_wrap():
    rng = np.random.default_rng(1)
    for _ in range(200):
        task = tasks.sample(rng)
        assert task.cargos[0] == (0.0, 0.0, 1.0) and 1 <= len(task.cargos) <= 3
        assert task.max_length is None or task.max_length >= geometry.body_length(task, None) + 0.5
        assert task.max_area is None or task.max_area >= 1.3 * geometry.body_area(task, None) - 0.01


def test_the_paper_names_every_rule():
    task = Task(cargos=((0.0, 0.0, 1.0), (1.5, 0.2, 0.6)), reynolds=75.0, max_length=4.5, max_area=2.0)
    paper = tasks.describe(task)
    rules = ("Reynolds number 75", "centre (1.5, 0.2) diameter 0.6", "at most 4.5 long", "at most 2", "64 vertices")
    assert all(rule in paper for rule in rules)
    assert "no limit" in tasks.describe(Task())


def test_answers_are_read_out_of_prose_and_bad_ones_refused():
    assert tasks.read_answer('Sure. ```json\n{"points": [[0, 1], [2, 3.5], [4, 5]]}\n``` Good luck.') == [
        [0.0, 1.0], [2.0, 3.5], [4.0, 5.0]]
    assert tasks.read_answer('{"points": [[0, 0]]} then better: {"points": [[1, 1], [2, 2], [3, 0]]}')[0] == [1.0, 1.0]
    bad = ("no json here", '{"points": "many"}', '{"points": [[1, "a"]]}', '{"points": [[1, NaN], [0, 0], [1, 1]]}')
    assert all(tasks.read_answer(text) is None for text in bad)


def test_area_and_length_do_not_depend_on_the_flow_grid():
    task = Task()
    assert abs(geometry.body_area(task, None) - np.pi / 4) < 2e-3
    assert abs(geometry.body_area(task, SQUARE) - 4.0) < 1e-9
    assert geometry.body_length(task, SQUARE) == 2.0 and geometry.body_length(task, None) == 1.0


def test_limits_are_enforced():
    assert geometry.check(Task(), SQUARE) is None
    assert "long" in geometry.check(Task(max_length=1.9), SQUARE)
    assert "area" in geometry.check(Task(max_area=3.9), SQUARE)


def test_every_outline_of_the_family_is_allowed():
    rng = np.random.default_rng(2)
    task = Task()
    low, high = shapes.bounds(task.x_min, task.x_max)
    for _ in range(200):
        points = shapes.outline(rng.uniform(low, high), task.y_max)
        assert len(points) == task.max_vertices and geometry.check(task, points) is None
    mirrored = shapes.outline(shapes.mirror(rng.uniform(low, high)), task.y_max)
    upper = sorted(p for p in mirrored if p[1] > 0)
    lower = sorted([p[0], -p[1]] for p in mirrored if p[1] < 0)
    assert upper == lower
