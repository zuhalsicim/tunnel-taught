# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The package for the Environments Hub (environments/tunnel_taught_exam): found by its id, it holds the prompts of
`environment` and rewards an answer exactly as `environment` does.

It needs `verifiers`, which runs on Linux and macOS only, so the job `environment` in .github/workflows/ci.yml
installs it and runs this file; everywhere else it is skipped."""
import asyncio
import json
import math
from types import SimpleNamespace

import pytest

vf = pytest.importorskip("verifiers.v1")

from tunnel_taught_exam.taskset import ExamConfig, ExamData, ExamTask, ExamTaskConfig  # noqa: E402

from tunnel_taught import environment, judge, school  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

SMALL = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.4)
KITE = [[-1.0, 0.1], [0.1, 0.45], [2.0, 0.0], [0.1, -0.45]]


def test_the_taskset_is_found_by_its_id_and_holds_the_environments_prompts() -> None:
    taskset = vf.load_taskset(vf.taskset_config_type("tunnel-taught-exam")(id="tunnel-taught-exam", tasks=20))
    tasks = list(taskset)
    rows = environment.rows(20)
    assert [task.data.task for task in tasks] == [row["task"] for row in rows]
    assert [task.data.prompt_text for task in tasks] == [row["prompt"][0]["content"] for row in rows]
    assert len({task.key for task in tasks}) == len(tasks)  # the hub needs distinct keys, even for repeated tasks
    assert all(task.config.judge == "practice" for task in tasks)


def test_the_exam_is_its_own_task_and_is_judged_officially_when_asked() -> None:
    config = ExamConfig(id="tunnel-taught-exam", exam=True, task=ExamTaskConfig(judge="official"))
    [task] = vf.load_taskset(config)
    assert environment.decode(task.data.task) == Task()
    assert task.config.judge == "official"


@pytest.mark.parametrize("judge_name", environment.JUDGES)
def test_an_answer_earns_what_the_environment_gives_it(monkeypatch, judge_name: str) -> None:
    monkeypatch.setattr(judge, "AGREEMENT", math.inf)  # the small tunnel's grid positions lie far apart
    monkeypatch.setattr(judge, "OFFICIAL_CELLS", 8)
    data = ExamData(prompt="the paper", task=environment.encode(SMALL))
    task = ExamTask(data, ExamTaskConfig(judge=judge_name, device="cpu"))
    for reply in [json.dumps({"points": KITE}), "no idea"]:
        got = asyncio.run(task.saved(SimpleNamespace(last_reply=reply)))
        expected = environment.reward_function(judge_name, "cpu")(completions=[reply], task=[data.task])[0]
        assert got == expected
    assert asyncio.run(task.saved(SimpleNamespace(last_reply="no idea"))) == school.NO_OUTLINE
