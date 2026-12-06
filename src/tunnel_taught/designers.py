"""Designers that can sit the exam: a random search, a language model behind a chat endpoint, and anyone
who can read and write a file."""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from . import shapes
from .exam import Designer, Turn
from .tasks import Task

RETRIES = 4  # free endpoints answer "too many requests" now and then, or drop the line
BUSY = (429, 500, 502, 503, 504)
WAIT = 15.0  # seconds before the second try; each later try waits that much longer


def random_search(seed: int) -> Designer:
    """Draws every outline by chance from the shape family. The baseline every other designer has to beat."""
    rng = np.random.default_rng(seed)

    def designer(task: Task, paper: str, turns: list[Turn]) -> str:
        low, high = shapes.bounds(task.x_min, task.x_max)
        return json.dumps({"points": shapes.outline(rng.uniform(low, high), task.y_max)})

    return designer


def desk(folder: Path, look: float = 1.0) -> Designer:
    """A designer at a desk: a person, or an agent that reads and writes files. The paper is put down as
    question-1.txt and every later question holds the exam's feedback. The answer to question N is whatever
    is saved as answer-N.txt. Nothing else passes between the exam and the desk."""
    folder.mkdir(parents=True, exist_ok=True)

    def designer(task: Task, paper: str, turns: list[Turn]) -> str:
        number = len(turns) + 1
        (folder / f"question-{number}.txt").write_text(turns[-1].feedback if turns else paper, encoding="utf-8")
        answer = folder / f"answer-{number}.txt"
        while not answer.exists():
            time.sleep(look)
        time.sleep(look)  # the file may still be being written
        # Bytes that are no text become question marks: the exam then refuses the answer like any other.
        return answer.read_text(encoding="utf-8", errors="replace")

    return designer


def chat_model(url: str, model: str, key: str, timeout: float = 300.0, max_tokens: int | None = None) -> Designer:
    """A language model behind an OpenAI-style chat endpoint. The model sees the paper, then its own
    answers and the exam's feedback in turn, and nothing else. max_tokens is only sent when given: some
    endpoints cut an answer short by default, others refuse a length above their own limit."""

    def designer(task: Task, paper: str, turns: list[Turn]) -> str:
        messages = [{"role": "user", "content": paper}]
        for turn in turns:
            # Some endpoints refuse an empty assistant message.
            messages.append({"role": "assistant", "content": turn.reply or "(no answer)"})
            messages.append({"role": "user", "content": turn.feedback})
        length = {"max_tokens": max_tokens} if max_tokens else {}
        body = json.dumps({"model": model, "messages": messages, **length}).encode()
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        request = urllib.request.Request(url, body, headers)
        for attempt in range(RETRIES):
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    return json.load(response)["choices"][0]["message"]["content"] or ""
            except urllib.error.HTTPError as error:
                if error.code not in BUSY or attempt == RETRIES - 1:
                    raise
            except (urllib.error.URLError, TimeoutError):  # no connection, or no answer in time
                if attempt == RETRIES - 1:
                    raise
            time.sleep(WAIT * (attempt + 1))
        raise AssertionError("unreachable")

    return designer
