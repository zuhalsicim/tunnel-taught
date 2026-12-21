# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The environment: its prompts are the exam's paper, its tasks travel as text and come back the same, and its
reward is the board's "saved" under the judge it names, for every answer in the order it came."""
import json
import math
from concurrent.futures import ThreadPoolExecutor

import pytest

from tunnel_taught import environment, exam, judge, school
from tunnel_taught.tasks import Task

SMALL = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.4)
OTHER = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.4, reynolds=50.0)
KITE = [[-1.0, 0.1], [0.1, 0.45], [2.0, 0.0], [0.1, -0.45]]
OUTSIDE = [[-1.0, 0.1], [0.1, 0.45], [20.0, 0.0], [0.1, -0.45]]


@pytest.fixture(autouse=True)
def small_official_judge(monkeypatch):
    """The tunnel of these tests is short and coarse: the official judge runs it with 8 cells, and its grid
    positions may lie further apart than a real score allows. Each test starts without the bare drags of
    the one before."""
    monkeypatch.setattr(judge, "AGREEMENT", math.inf)
    monkeypatch.setattr(judge, "OFFICIAL_CELLS", 8)
    environment.bare_drag.cache_clear()
    exam.bare_cargo.cache_clear()


def answer(points: list) -> str:
    return json.dumps({"points": points})


def test_a_task_comes_back_from_its_text_as_the_same_task() -> None:
    for task in [*school.training_tasks(50), Task(), SMALL]:
        assert environment.decode(environment.encode(task)) == task
        hash(environment.decode(environment.encode(task)))  # a Task is a key of the caches only with tuples


def test_the_prompts_are_the_papers_of_the_schools_tasks_and_the_exam_is_kept_for_evaluation() -> None:
    rows = environment.rows(30)
    drawn = school.training_tasks(30)
    assert [environment.decode(row["task"]) for row in rows] == drawn
    assert [row["prompt"] for row in rows] == [[{"role": "user", "content": exam.paper(task)}] for task in drawn]
    assert Task() not in drawn
    assert [environment.decode(row["task"]) for row in environment.exam_rows()] == [Task()]


def test_the_practice_reward_is_the_share_of_the_bare_cargos_practice_drag_saved() -> None:
    reward = environment.reward_function("practice", device="cpu")
    texts = [f"A pointed nose. {answer(KITE)}", "no idea", answer(OUTSIDE)]
    got = reward(completions=texts, task=[environment.encode(SMALL)] * 3)
    bare, kite = judge.practice(SMALL, [None, KITE], "cpu")
    assert got[0] == pytest.approx(1 - kite["drag"] / bare["drag"])
    assert got[1:] == [school.NO_OUTLINE, school.REFUSED]
    assert reward.__name__ == "tunnel_practice"


def test_the_official_reward_is_the_boards_saved() -> None:
    reward = environment.reward_function("official", device="cpu")
    [got] = reward(completions=[answer(KITE)], task=[environment.encode(SMALL)])
    scored = exam.sit(SMALL, lambda task, paper, turns: answer(KITE), budget=1, device="cpu", official_cells=8)
    assert got == pytest.approx(1 - scored["drag"] / scored["bare_drag"])


def test_answers_of_several_tasks_are_rewarded_in_the_order_they_came_and_chats_are_read_too() -> None:
    reward = environment.reward_function("practice", device="cpu")
    codes = [environment.encode(task) for task in (SMALL, OTHER, SMALL, OTHER)]
    chats = [[{"role": "assistant", "content": answer(KITE)}]] * 4
    got = reward(completions=chats, task=codes)
    alone = [reward(completions=[chat], task=[code])[0] for chat, code in zip(chats, codes, strict=True)]
    assert got == alone
    assert got[0] != got[1]  # the two tasks differ, so the order is checked


def test_there_are_two_judges_and_no_third() -> None:
    with pytest.raises(ValueError, match="judge"):
        environment.reward_function("guess")


def test_answers_that_never_ran_are_rewarded_without_running_the_bare_cargo(monkeypatch) -> None:
    def no_bare(*_):
        raise AssertionError("the bare cargo was run")

    monkeypatch.setattr(environment, "bare_drag", no_bare)
    reward = environment.reward_function("official", device="cpu")
    texts = ["no idea", answer(OUTSIDE)]
    assert reward(completions=texts, task=[environment.encode(SMALL)] * 2) == [school.NO_OUTLINE, school.REFUSED]


def test_answers_judged_on_several_threads_at_once_all_get_their_reward() -> None:
    # A trainer may score rollouts on threads; the tunnel's Warp graph must not be recorded twice at once.
    reward = environment.reward_function("practice", device="cpu")
    code = environment.encode(SMALL)
    alone = reward(completions=[answer(KITE)], task=[code])
    with ThreadPoolExecutor(4) as pool:
        together = list(pool.map(lambda _: reward(completions=[answer(KITE)], task=[code]), range(4)))
    assert together == [alone] * 4


def test_empty_or_null_chat_completions_do_not_crash() -> None:
    assert environment.text_of([]) == ""
    assert environment.text_of([{"role": "assistant", "content": None}]) == ""  # type: ignore[list-item]
    reward = environment.reward_function("practice", device="cpu")
    code = environment.encode(SMALL)
    assert reward(completions=[[], [{"role": "assistant"}]], task=[code, code]) == [school.NO_OUTLINE] * 2
