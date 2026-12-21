# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""tunnel-taught-exam: design a body that carries cargo through a wind tunnel with the least drag.

The model reads the exam paper of Tunnel-Taught and answers with one outline as JSON. A lattice Boltzmann
tunnel measures the drag of the body, and the reward is the share of the bare cargo's drag that the design
removed: about 0.27 for the best designs on the board, 0 for a body that changes nothing, negative for one
that makes things worse, -0.5 for an outline the rules refuse and -1 for an answer without an outline.

Everything here comes from `tunnel_taught.environment`; this file only puts it into the `verifiers.v1` form.
Train with the practice judge (the default) and evaluate with the official one:

  vf-run tunnel-taught-exam -n 8 -r 4
  vf-run tunnel-taught-exam --env.taskset.exam true --env.taskset.task.judge official -r 8

The practice judge is one run on a coarse grid. A strong enough search could learn shapes that suit its grid
and not the air; the official judge, four grid positions on a grid twice as fine, is the check for that.
"""
import asyncio
from typing import Literal

import verifiers.v1 as vf

from tunnel_taught import environment, school


class ExamData(vf.TaskData):
    task: str
    """The tunnel and its rules as JSON (`tunnel_taught.environment.encode`)."""


class ExamTaskConfig(vf.TaskConfig):
    judge: Literal["practice", "official"] = "practice"
    """The judge that gives the reward: practice to train, official to evaluate."""
    device: str | None = None
    """Where the tunnel runs, as Warp names it ("cpu", "cuda:0"); unset takes Warp's default."""


class ExamTask(vf.Task[ExamData, vf.State, ExamTaskConfig]):
    @vf.stop
    async def one_answer(self, trace: vf.Trace) -> bool:
        return trace.num_turns >= 1

    @vf.reward(weight=1.0)
    async def saved(self, trace: vf.Trace) -> float:
        # The tunnel holds the processor or the card for seconds; the rollouts of other tasks go on meanwhile.
        [row] = await asyncio.to_thread(environment.judged, environment.decode(self.data.task), [trace.last_reply],
                                        self.config.judge, self.config.device)
        return row["reward"]


class ExamConfig(vf.TasksetConfig):
    task: ExamTaskConfig = ExamTaskConfig()
    tasks: int = 64
    """Training tasks, drawn the way the exam draws its tasks; the exam's own task is never among them."""
    seed: int = school.TRAINING_SEED
    exam: bool = False
    """The exam's own task alone, to evaluate on, instead of the training tasks."""


class TunnelTaughtExam(vf.Taskset[ExamTask, ExamConfig]):
    def load(self) -> list[ExamTask]:
        rows = environment.exam_rows() if self.config.exam else environment.rows(self.config.tasks, self.config.seed)
        # Tasks without limits and with one cargo are drawn more than once; their number keeps them apart.
        return [ExamTask(ExamData(id=str(number), prompt=row["prompt"], task=row["task"]), self.config.task)
                for number, row in enumerate(rows)]
