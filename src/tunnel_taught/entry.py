# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The open board: an entry from anyone, checked against the official judge before it gets a row.

An entry is one file of attempts, as `scripts/run_exam.py` writes them with `--practice-device cpu
--official-desk`. Its practice halves are run again from the replies alone (`exam.replay`), and its best
outlines are scored again at the official desk. The entry stands only if both find what the file says.
The rules are entry 34 of DECISIONS.md."""
import json
import math
import re
import urllib.request
from datetime import date

from . import exam, judge
from .geometry import Polygon
from .tasks import Task

DESK = "https://zuhalsicim-tunnel-taught-desk.hf.space"
# Four cards of four generations gave the recorded official scores to the fourth decimal (entry 17).
# A card and a processor can differ in the fifth. Anything beyond that is not the same exam.
TOLERANCE = 1e-4
MOST_ATTEMPTS = 10
# The first day of the open board. An entry dated before it was not sat for the open board.
OPENED = date(2026, 12, 7)
NAME = re.compile(r"[a-z0-9][a-z0-9.-]{0,62}")
# Names the page gives to rows of its own: "cargo" is the bare cargo every drag is compared with.
RESERVED = frozenset({"cargo"})
ENTRANT = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")  # a GitHub user name
LONGEST_REPLY = 200_000  # characters; the longest reply of the sitting so far was below 60,000
# The fields of a line that `scripts/run_exam.py` writes around what the exam returns.
HEAD = {"designer", "task", "attempt", "seconds", "practice_device", "entry"}
# Written from the entry files when the page is published (DECISIONS.md, entry 58). Until then an entry had to
# bring them, so a pull request that still does is told why they have to go.
WRITTEN_FROM_THE_ENTRIES = ("results/exam_board.json", "web/src/data/exam.json", "web/src/data/challenge.json")


class Rejected(ValueError):
    """The entry is not what it says it is, or breaks a rule of the open board."""


class DeskError(OSError):
    """The desk gave no answer. That says nothing about the entry: check it again later."""


def read_events(text: str) -> dict:
    """The answer in the event stream of a Gradio call: the result of its last "complete" event."""
    event, outcome = None, None
    for line in text.splitlines():
        if line.startswith("event:"):
            event = line.removeprefix("event:").strip()
        elif line.startswith("data:") and event in ("complete", "error"):
            data = line.removeprefix("data:").strip()
            if event == "error":
                try:
                    reason = json.loads(data).get("error", data)
                except (ValueError, AttributeError):
                    reason = data
                raise DeskError(f"the desk answered with an error: {reason}")
            try:
                outcome = json.loads(data)
            except (ValueError, RecursionError):
                raise DeskError(f"the desk's answer is not JSON: {data[:200]!r}") from None
    if not (isinstance(outcome, list) and outcome and isinstance(outcome[0], dict)):
        raise DeskError("the desk's answer ended without a result")
    return outcome[0]


def desk(token: str | None = None, url: str = DESK, timeout: float = 900.0) -> exam.Measure:
    """The official judge at the official desk (entry 17), for `exam.score`. A token is optional: without
    one the call runs on ZeroGPU's small allowance for visitors who are not signed in."""
    headers = {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {token}"} if token else {})

    def measure(outline: Polygon | None) -> dict:
        body = json.dumps({"data": ["" if outline is None else json.dumps(outline)]}).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{url}/gradio_api/call/score", body, headers),
                                        timeout=timeout) as response:
                event = json.load(response)["event_id"]
            with urllib.request.urlopen(urllib.request.Request(f"{url}/gradio_api/call/score/{event}",
                                                               headers=headers), timeout=timeout) as response:
                text = response.read().decode("utf-8")
        except (OSError, ValueError, KeyError) as error:
            raise DeskError(f"the desk could not be reached: {type(error).__name__}: {error}") from error
        result = read_events(text)
        if "judge" in result and result["judge"] != judge.VERSION:
            raise DeskError(f"the desk runs judge {result['judge']} and this code judge {judge.VERSION}")
        # What the desk says about itself (which card, how long) is not part of a score.
        return {key: value for key, value in result.items() if key not in ("judge", "card", "seconds")}

    return measure


def changes(files: str) -> str:
    """The entry file of a pull request, from the list of its files that GitHub gives: one line per file,
    its status and its path, apart by a tab. A pull request that does anything but add one entry file is
    turned away."""
    entries, written = [], []
    for line in files.splitlines():
        status, _, path = line.partition("\t")
        if status == "added" and path.startswith("results/exam/") and path.endswith(".jsonl") \
                and NAME.fullmatch(path.removeprefix("results/exam/").removesuffix(".jsonl")):
            entries.append(path)
        elif path in WRITTEN_FROM_THE_ENTRIES:
            written.append(path)
        else:
            raise Rejected(f"an entry adds one file under results/exam/ and changes nothing else; "
                           f"this pull request also changes {path!r} ({status})")
    if written:
        raise Rejected(f"an entry is its own file alone. Take {', '.join(written)} out of the pull request: "
                       f"they are written from the entry files after the merge")
    if len(entries) != 1:
        raise Rejected(f"an entry adds exactly one file under results/exam/, and this one adds {len(entries)}")
    return entries[0]


def _turn_ok(turn: object) -> bool:
    return (isinstance(turn, dict) and isinstance(turn.get("reply"), str) and len(turn["reply"]) <= LONGEST_REPLY
            and isinstance(turn.get("feedback"), str))


def rules(name: str, lines: list, today: date) -> None:
    """The rules every line of an entry keeps before anything is run. Raises Rejected with the first broken one."""
    if not NAME.fullmatch(name):
        raise Rejected(f"{name!r} is no name for the board: small letters, digits, dots and dashes, up to 63")
    if name in RESERVED:
        raise Rejected(f"{name!r} is no name for the board: the page uses it for a row of its own")
    if not 1 <= len(lines) <= MOST_ATTEMPTS:
        raise Rejected(f"an entry holds 1 to {MOST_ATTEMPTS} attempts, and this one {len(lines)}")
    seen, entrants = set(), set()
    for number, line in enumerate(lines, 1):
        where = f"line {number}"
        if not isinstance(line, dict):
            raise Rejected(f"{where} is no JSON object")
        if line.get("designer") != name:
            raise Rejected(f"{where} is by {line.get('designer')!r}, and the file is {name!r}")
        if line.get("task") != 0:
            raise Rejected(f"{where}: the open board is the first task, task 0")
        attempt = line.get("attempt")
        if type(attempt) is not int or attempt < 0 or attempt in seen:
            raise Rejected(f"{where}: attempt {attempt!r} is not a new number")
        seen.add(attempt)
        if line.get("practice_device") != "cpu":
            # The replay runs on a processor, and a card can differ from it in the fifth decimal (entry 15).
            raise Rejected(f"{where}: the practice runs of an entry are on a processor (--practice-device cpu)")
        seconds = line.get("seconds")
        if type(seconds) not in (int, float) or not 0 <= seconds < 1e7:
            raise Rejected(f"{where}: seconds must be a number of seconds")
        entry = line.get("entry")
        if not isinstance(entry, dict) or not isinstance(entry.get("by"), str) or not ENTRANT.fullmatch(entry["by"]):
            raise Rejected(f"{where}: entry.by must be the GitHub name of whoever enters the designer")
        try:
            sat = date.fromisoformat(entry.get("date"))
        except (TypeError, ValueError):
            raise Rejected(f"{where}: entry.date must be a date, YYYY-MM-DD") from None
        if not OPENED <= sat <= today:
            raise Rejected(f"{where}: entry.date {sat} is not between {OPENED} and today")
        entrants.add(entry["by"])
        if "turns" not in line:  # a lost attempt: it counts as lost, and there is nothing to run again
            unfinished = line.get("unfinished", [])
            if line.get("ok") is not False or not isinstance(line.get("error"), str) \
                    or not set(line) <= HEAD | {"ok", "error", "unfinished"} \
                    or not isinstance(unfinished, list) or len(unfinished) > 2 * exam.BUDGET \
                    or not all(map(_turn_ok, unfinished)):
                raise Rejected(f"{where}: a lost attempt holds ok false, its error and what was answered, "
                               f"and nothing else")
            continue
        if line.get("judge") != judge.VERSION:
            raise Rejected(f"{where}: the open board scores with judge {judge.VERSION}")
        turns = line["turns"]
        if not isinstance(turns, list) or not 1 <= len(turns) <= 2 * exam.BUDGET or not all(map(_turn_ok, turns)):
            raise Rejected(f"{where}: turns must be 1 to {2 * exam.BUDGET} answers, each a reply and its feedback")
    if len(entrants) != 1:
        raise Rejected(f"one entry has one entrant, and this one names {sorted(entrants)}")


def confirm(task: Task, line: dict, device: str = "cpu", budget: int = exam.BUDGET) -> dict:
    """The practice half of one attempt as this machine runs it. Raises Rejected if it tells the designer
    anything else than the file says, or measures another drag for any answer."""
    label = f"attempt {line['attempt']}"
    try:
        again = exam.replay(task, line, budget, device)
    except ValueError as error:
        raise Rejected(f"{label}: {error}") from None
    again = json.loads(json.dumps(again))  # the form the file has: lists, not tuples
    for number, (here, there) in enumerate(zip(again["turns"], line["turns"], strict=True), 1):
        if here != there:
            # The feedback agreed; then a number behind it differs, such as a drag past the fourth decimal.
            field = next(key for key in sorted(set(here) | set(there))
                         if (key in here) != (key in there) or here.get(key) != there.get(key))
            raise Rejected(f"{label}, answer {number}: the file has {field} {there.get(field)!r}, "
                           f"and this machine finds {here.get(field)!r}")
    for key in ("runs", "answers"):
        if line.get(key) != again[key]:
            raise Rejected(f"{label}: the file has {key} {line.get(key)!r}, and this machine finds {again[key]}")
    return again


def compare(line: dict, scored: dict) -> None:
    """Raises Rejected unless the score in the file is the one the official judge gives, within TOLERANCE,
    and the file holds no field besides those."""
    label = f"attempt {line['attempt']}"
    # Every other field is one the board or the page could read, and nothing here would have checked it.
    unchecked = set(line) - set(scored) - HEAD
    if unchecked:
        raise Rejected(f"{label}: the file has fields the exam does not write: {sorted(unchecked)}")
    for key in ("ok", "points", "practice_drag", "error"):
        if line.get(key) != scored.get(key):
            raise Rejected(f"{label}: the file has {key} {line.get(key)!r}, and the official judge {scored.get(key)!r}")
    for key in ("drag", "spread", "bare_drag"):
        claimed, measured = line.get(key), scored.get(key)
        if (claimed is None) != (measured is None):
            raise Rejected(f"{label}: the file has {key} {claimed!r}, and the official judge {measured!r}")
        if measured is not None and (type(claimed) not in (int, float) or not math.isfinite(claimed)
                                     or abs(claimed - measured) > TOLERANCE):
            raise Rejected(f"{label}: the file has {key} {claimed!r}, and the official judge {measured:.6f}")


def check(task: Task, line: dict, measure: exam.Measure, device: str = "cpu", budget: int = exam.BUDGET) -> dict:
    """One attempt of an entry, run again and scored again. Returns the score of the official judge."""
    if "turns" not in line:
        return line
    scored = exam.score(task, confirm(task, line, device, budget), measure=measure)
    compare(line, scored)
    return scored
