"""Where the agent's tunnel runs happen: on this machine, at the official desk, or (in the tests) in a
stand-in that answers at once.

The desk is the Space of entry 17. It measures on the standard tunnel only; the limits of a wish (length,
area) are rules about the outline and not about the flow, so they are checked here before any run."""
import json
import os
from typing import Protocol

from .. import geometry
from ..geometry import Polygon
from ..tasks import Task

DESK = "ZuhalSicim/tunnel-taught-desk"


class Judges(Protocol):
    def practice(self, task: Task, points: Polygon) -> dict: ...
    def official(self, task: Task, points: Polygon) -> dict: ...


def refused(task: Task, points: Polygon) -> dict | None:
    error = geometry.check(task, points)
    return {"ok": False, "error": error} if error else None


class Local:
    """The judges of this repository on this machine. The official one needs a graphics card to be quick."""

    def __init__(self, device: str | None = None):
        self.device = device

    def practice(self, task: Task, points: Polygon) -> dict:
        from .. import judge

        return refused(task, points) or judge.practice(task, [points], self.device)[0]

    def official(self, task: Task, points: Polygon) -> dict:
        from .. import judge

        return refused(task, points) or judge.official(task, [points], self.device)[0]


class Desk:
    """Both judges at the official desk on Hugging Face. Its practice endpoint is the page's judge."""

    def __init__(self, space: str = DESK, token: str | None = None):
        from gradio_client import Client

        from huggingface_hub import get_token

        self.client = Client(space, token=token or os.environ.get("HF_TOKEN") or get_token(), verbose=False)

    def _call(self, api: str, task: Task, points: Polygon) -> dict:
        return refused(task, points) or self.client.predict(json.dumps(points), api_name=api)

    def practice(self, task: Task, points: Polygon) -> dict:
        return self._call("/practice", task, points)

    def official(self, task: Task, points: Polygon) -> dict:
        return self._call("/score", task, points)


class StandIn:
    """Answers at once with a made-up drag that rewards a long, slim body: enough for the tests to see the
    agent's loop, budgets and defences work. It is no tunnel, and no number of it is ever reported."""

    BARE = 1.55

    def __init__(self):
        self.runs = {"practice": 0, "official": 0}

    def _drag(self, task: Task, points: Polygon) -> dict:
        bad = refused(task, points)
        if bad:
            return bad
        length = geometry.body_length(task, points)
        area = geometry.body_area(task, points)
        drag = self.BARE * (0.62 + 0.38 / max(1.0, length) ** 0.5) + 0.02 * max(0.0, area - 2.5)
        return {"ok": True, "drag": round(drag, 6), "area": area, "length": length}

    def practice(self, task: Task, points: Polygon) -> dict:
        self.runs["practice"] += 1
        return self._drag(task, points)

    def official(self, task: Task, points: Polygon) -> dict:
        self.runs["official"] += 1
        result = self._drag(task, points)
        return {**result, "spread": 0.001} if result["ok"] else result


class Split:
    """Practice on one judge, official on another: the scripts practise on this machine's card and score at
    the desk, so an official score needs no long run here."""

    def __init__(self, practice: Judges, official: Judges):
        self.practice_judge, self.official_judge = practice, official

    def practice(self, task: Task, points: Polygon) -> dict:
        return self.practice_judge.practice(task, points)

    def official(self, task: Task, points: Polygon) -> dict:
        return self.official_judge.official(task, points)
