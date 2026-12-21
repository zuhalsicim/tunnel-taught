# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Designers that can sit the exam: a random search, a language model behind a chat endpoint, and anyone
who can read and write a file."""
import io
import json
import os
import stat
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from . import school, shapes
from .exam import Designer, Turn
from .tasks import ANSWER_CHARACTERS, Task

RETRIES = 4  # free endpoints answer "too many requests" now and then, or drop the line
BUSY = (429, 500, 502, 503, 504)
WAIT = 15.0  # seconds before the second try; each later try waits that much longer
ANSWER_BYTES = 4 * ANSWER_CHARACTERS  # a character takes at most four bytes as UTF-8


def random_search(seed: int) -> Designer:
    """Draws every outline by chance from the shape family. The baseline every other designer has to beat."""
    rng = np.random.default_rng(seed)

    def designer(task: Task, _paper: str, _turns: list[Turn]) -> str:
        low, high = shapes.bounds(task.x_min, task.x_max)
        return json.dumps({"points": shapes.outline(rng.uniform(low, high), task.y_max)})

    return designer


def desk(folder: Path, look: float = 1.0) -> Designer:
    """A designer at a desk: a person, or an agent that reads and writes files. The paper is put down as
    question-1.txt and every later question holds the exam's feedback. The answer to question N is whatever
    is saved as answer-N.txt. Nothing else passes between the exam and the desk.

    The exam makes the folder itself and turns away one that is already there. It may hold the answers of
    an earlier attempt, or another run may be sitting at it right now; making the folder is the one step
    that only one of two runs can do.

    The exam does not trust what lies in that folder afterwards: a question is put down as a new file and
    never written through a name that is taken (`lay`), and only a plain file is an answer (`settled`).

    A desk can also end its attempt: a plain file stopped.txt, holding the reason, stops the wait for an
    answer with `Stopped`. A courier needs this when the app it carries answers for breaks down in the
    middle of an attempt (DECISIONS.md, entry 18). The attempt is then lost, and what was answered until then
    is kept with it."""
    try:
        folder.mkdir(parents=True)
    except FileExistsError:
        raise FileExistsError(f"{folder} is already there. Every attempt needs a new desk of its own.") from None

    def designer(_task: Task, paper: str, turns: list[Turn]) -> str:
        number = len(turns) + 1
        lay(folder / f"question-{number}.txt", turns[-1].feedback if turns else paper)
        return settled(folder / f"answer-{number}.txt", look, folder / STOP)

    return designer


def lay(file: Path, text: str) -> None:
    """Put a new file on the desk. The name has to be free: a link planted under it would be followed, and
    the exam would write wherever the link points, with its own rights."""
    with file.open("x", encoding="utf-8") as new:
        new.write(text)


STOP = "stopped.txt"
STOP_BYTES = 1000  # of a reason, the exam keeps this much


class Stopped(OSError):
    """The desk ended its attempt before it answered."""


def plain(file: Path) -> os.stat_result | None:
    """The status of a plain file with one name; None for anything else, or for nothing."""
    try:
        status = file.lstat()
    except FileNotFoundError:
        return None
    return status if stat.S_ISREG(status.st_mode) and status.st_nlink == 1 else None


def stopped(stop: Path) -> None:
    """Raises `Stopped` if `stop` is a plain file with one name, with the start of its text as the reason.
    Like an answer, the reason is read only from the file that was looked at."""
    status = plain(stop)
    if status is None:
        return
    try:
        # Without blocking: a named pipe put under the name between the look and the open would otherwise
        # hold the exam at this line, and with it the record of the attempt and every later attempt.
        handle = os.open(stop, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    except FileNotFoundError:  # taken away between the look and the open
        return
    with os.fdopen(handle, "rb") as file:
        if not os.path.samestat(status, os.fstat(file.fileno())):
            return
        reason = file.read(STOP_BYTES).decode("utf-8", errors="replace").strip()
    raise Stopped(f"stopped at the desk: {reason}")


def settled(answer: Path, look: float, stop: Path | None = None) -> str:
    """The text of an answer file, once it holds something and has not changed for one look. An editor or a
    shell creates the file before the text is in it, so a file that is empty or still changing is no answer
    yet. A quiet file is the desk's rule for "finished" and not a proof of it: whoever writes with pauses
    writes somewhere else and moves the file to the desk.

    Only a plain file with one name is an answer. Through a link, or a second name of another file, the exam
    would read that file with its own rights and copy it into the record of the attempt. Under such a name
    it goes on waiting, as it does while the file is missing. Of an answer longer than the exam looks at,
    the end is read. A plain file `stop` ends the wait with `Stopped` and the start of its text."""
    seen = None
    while True:
        if stop:
            stopped(stop)
        now = None
        try:
            status = answer.lstat()
            if stat.S_ISREG(status.st_mode) and status.st_nlink == 1 and status.st_size:
                now = (status.st_size, status.st_mtime_ns)
            if now and now == seen:
                with answer.open("rb") as file:
                    # What was opened has to be the file that was looked at, not a link put there since.
                    if os.path.samestat(status, os.fstat(file.fileno())):
                        file.seek(max(0, status.st_size - ANSWER_BYTES))
                        # Bytes that are no text become question marks: the exam refuses such an answer like
                        # any other.
                        return io.TextIOWrapper(file, encoding="utf-8", errors="replace").read(ANSWER_BYTES)
                now = None
        except FileNotFoundError:  # not there yet, or taken away between the look and the read
            now = None
        seen = now
        time.sleep(look)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is answered with its own HTTP error. Following it would send the key in the request's
    headers to whatever address the endpoint names, plain http included."""

    def redirect_request(self, _req, _fp, _code, _msg, _headers, _newurl):
        return None


# The opener for chat endpoints: a question with a key goes to the address it was given and nowhere else.
STAY = urllib.request.build_opener(_NoRedirect)


def chat_model(url: str, model: str, key: str, timeout: float = 300.0, max_tokens: int | None = None,
               effort: str | None = None) -> Designer:
    """A language model behind an OpenAI-style chat endpoint. The model sees the paper, then its own
    answers and the exam's feedback in turn, and nothing else. max_tokens is only sent when given: some
    endpoints cut an answer short by default, others refuse a length above their own limit. So is effort,
    the endpoint's reasoning_effort, for a model that at its default thinks past its whole answer length
    (DECISIONS.md, entry 28)."""

    def designer(_task: Task, paper: str, turns: list[Turn]) -> str:
        messages = school.conversation(paper, [turn.reply for turn in turns], [turn.feedback for turn in turns])
        length = {"max_tokens": max_tokens} if max_tokens else {}
        thinking = {"reasoning_effort": effort} if effort else {}
        body = json.dumps({"model": model, "messages": messages, **length, **thinking}).encode()
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        request = urllib.request.Request(url, body, headers)
        for attempt in range(RETRIES):
            try:
                with STAY.open(request, timeout=timeout) as response:
                    # A model that spends its whole length on thinking sends a message without content.
                    # That is no answer, and not a fault of the line.
                    return json.load(response)["choices"][0]["message"].get("content") or ""
            except urllib.error.HTTPError as error:
                if error.code not in BUSY or attempt == RETRIES - 1:
                    raise
            except (urllib.error.URLError, TimeoutError):  # no connection, or no answer in time
                if attempt == RETRIES - 1:
                    raise
            time.sleep(WAIT * (attempt + 1))
        raise AssertionError("unreachable")

    return designer
