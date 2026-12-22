# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The open board: an honest entry stands, and an entry that was changed after it was sat is turned away."""
import copy
import importlib.util
import io
import json
import math
from datetime import date
from pathlib import Path

import pytest

from tunnel_taught import entry, exam, judge
from tunnel_taught.tunnel import Task

spec = importlib.util.spec_from_file_location(
    "check_entry", Path(__file__).resolve().parents[1] / "scripts/check_entry.py")
check_entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_entry)

SMALL = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.4)
KITE = [[-1.0, 0.1], [0.1, 0.45], [2.0, 0.0], [0.1, -0.45]]
BLUNT = [[-0.6, 0.0], [0.0, 0.6], [0.6, 0.0], [0.0, -0.6]]
BUDGET = 2
TODAY = date(2026, 12, 9)


@pytest.fixture(scope="module", autouse=True)
def any_spread():
    """A short, coarse tunnel, as in test_exam.py: these tests are about the check around the judge.
    For the whole module, because the honest entry is sat once for all of them."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(judge, "AGREEMENT", math.inf)
        yield


def measure(outline):
    """The official judge for these tests: on the processor and coarse, where the real one is the desk."""
    return judge.official(SMALL, [outline], "cpu", 8)[0]


def answer(points: list) -> str:
    return json.dumps({"points": points})


def sat(replies: list[str], attempt: int = 0) -> dict:
    """One honest attempt of an entry, through JSON as it arrives in a file."""
    designer = lambda task, paper, turns: replies[min(len(turns), len(replies) - 1)]  # noqa: E731
    result = exam.score(SMALL, exam.practise(SMALL, designer, BUDGET, "cpu"), measure=measure)
    line = {"designer": "my-model", "task": 0, "attempt": attempt, "seconds": 12.5, "practice_device": "cpu",
            "entry": {"by": "someone", "date": "2026-12-08"}, **result}
    return json.loads(json.dumps(line))


@pytest.fixture(scope="module")
def honest():
    return sat(["Pointed, I think.", answer(BLUNT), answer(KITE)])


def check(line: dict) -> dict:
    return entry.check(SMALL, line, measure, budget=BUDGET)


def test_an_honest_entry_stands(honest):
    entry.rules("my-model", [honest], TODAY)
    scored = check(honest)
    assert scored["ok"] and scored["drag"] == honest["drag"]


def test_an_official_drag_within_the_fourth_decimal_stands(honest):
    # Two cards can differ in the fifth decimal (entry 15). That is the same exam.
    line = copy.deepcopy(honest)
    line["drag"] += 0.6 * entry.TOLERANCE
    check(line)


def lower_drag(line):
    line["drag"] -= 0.001


def lower_practice_drag(line):
    line["practice_drag"] -= 0.01


def lower_told_drag(line):
    counted = next(turn for turn in line["turns"] if turn["result"] and turn["result"]["ok"])
    counted["feedback"] = counted["feedback"].replace("Drag ", "Drag 0", 1)  # feedback that was never given


def lower_measured_drag(line):
    # Past the fourth decimal: what the designer was told stays the same, the number behind it does not.
    counted = next(turn for turn in line["turns"] if turn["result"] and turn["result"]["ok"])
    counted["result"]["drag"] -= 1e-7


def swap_reply(line):
    # A better reply put in after the drags came back: the feedback in the file was given to another reply.
    line["turns"][1]["reply"] = answer(KITE)


def other_outline(line):
    line["points"] = BLUNT


def drop_answer(line):
    line["turns"].pop()


def fewer_runs(line):
    line["runs"] -= 1


def no_bare_cargo(line):
    del line["bare_drag"]


def not_a_number(line):
    # JSON as Python reads it can carry NaN, and NaN is no further from any number than the tolerance.
    line["drag"] = math.nan


def extra_field(line):
    # A field this machine does not write, with a value that reads like a missing one.
    line["turns"][0]["extra"] = None


def unchecked_field(line):
    # The page prefers this field to the practice drag, and only the owner's rescoring writes it.
    line["practice_again"] = 1.0


@pytest.mark.parametrize(("tamper", "complaint"), [
    (unchecked_field, r"fields the exam does not write: \['practice_again'\]"),
    (not_a_number, "the file has drag nan"),
    (extra_field, "answer 1: the file has extra"),
    (lower_drag, "the file has drag"),
    (lower_practice_drag, "the file has practice_drag"),
    (lower_told_drag, "was told"),
    (lower_measured_drag, "answer 2: the file has result"),
    (swap_reply, "answer 2 was told"),
    (other_outline, "the file has points"),
    (drop_answer, "the record ends"),
    (fewer_runs, "the file has runs"),
    (no_bare_cargo, "the file has bare_drag"),
])
def test_a_tampered_entry_is_turned_away(honest, tamper, complaint):
    line = copy.deepcopy(honest)
    tamper(line)
    with pytest.raises(entry.Rejected, match=complaint):
        check(line)


def test_the_comparison_alone_turns_away_an_unchecked_field(honest):
    # scripts/check_entry.py replays side by side and then calls compare, not check.
    scored = check(honest)
    with pytest.raises(entry.Rejected, match="practice_again"):
        entry.compare(changed(honest, practice_again=1.0), scored)


def lost(line: dict, **fields) -> dict:
    """A lost attempt of the same entry: the endpoint broke off, as run_exam.py writes it."""
    head = {key: copy.deepcopy(line[key]) for key in ("designer", "task", "seconds", "practice_device", "entry")}
    return head | {"attempt": 1, "ok": False, "error": "OSError: the endpoint went away", "unfinished": []} | fields


def test_a_lost_attempt_counts_as_lost_and_is_not_run(honest):
    gone = lost(honest)
    entry.rules("my-model", [honest, gone], TODAY)
    assert check(gone) is gone


def changed(line: dict, **fields) -> dict:
    return {**copy.deepcopy(line), **fields}


@pytest.mark.parametrize(("lines", "complaint"), [
    (lambda h: [], "1 to 10 attempts"),
    (lambda h: [changed(h, attempt=n) for n in range(11)], "1 to 10 attempts"),
    (lambda h: ["a line"], "no JSON object"),
    (lambda h: [changed(h, designer="claude-fable")], "the file is 'my-model'"),
    (lambda h: [changed(h, task=1)], "task 0"),
    (lambda h: [h, h], "not a new number"),
    (lambda h: [changed(h, attempt=True)], "not a new number"),
    (lambda h: [changed(h, practice_device="cuda")], "on a processor"),
    (lambda h: [changed(h, seconds="fast")], "seconds"),
    (lambda h: [changed(h, entry={"by": "", "date": "2026-12-08"})], "entry.by"),
    (lambda h: [changed(h, entry={"by": "a b", "date": "2026-12-08"})], "entry.by"),
    (lambda h: [changed(h, entry={"by": "someone", "date": "yesterday"})], "entry.date"),
    (lambda h: [changed(h, entry={"by": "someone", "date": "2026-12-01"})], "not between"),
    (lambda h: [changed(h, entry={"by": "someone", "date": "2027-01-01"})], "not between"),
    (lambda h: [h, changed(h, attempt=1, entry={"by": "another", "date": "2026-12-08"})], "one entrant"),
    (lambda h: [changed(h, judge=1)], "judge 2"),
    (lambda h: [changed(h, turns=[])], "turns must be"),
    (lambda h: [changed(h, turns=[{"reply": 3, "feedback": ""}])], "turns must be"),
    (lambda h: [changed(h, turns="many")], "turns must be"),
    (lambda h: [lost(h, practice_again=1.0)], "a lost attempt holds"),
    (lambda h: [lost(h, ok=True)], "a lost attempt holds"),
    (lambda h: [lost(h, error=None)], "a lost attempt holds"),
    (lambda h: [lost(h, unfinished=None)], "a lost attempt holds"),
    (lambda h: [lost(h, unfinished=[{"reply": None}])], "a lost attempt holds"),
])
def test_an_entry_that_breaks_a_rule_is_turned_away_before_anything_runs(honest, lines, complaint):
    with pytest.raises(entry.Rejected, match=complaint):
        entry.rules("my-model", lines(honest), TODAY)


@pytest.mark.parametrize("name", ["My-Model", "-model", "model/../x", "a" * 64, "", "cargo"])
def test_a_name_must_be_fit_for_the_board(honest, name):
    with pytest.raises(entry.Rejected, match="no name for the board"):
        entry.rules(name, [changed(honest, designer=name)], TODAY)


def as_the_workflow_checks(folder: Path, files: str, line: dict) -> None:
    """The route of .github/workflows/board.yml: the list of changes, then the file, its rules and its attempts."""
    path = folder / Path(entry.changes(files)).name
    path.write_text(json.dumps(line) + "\n", encoding="utf-8")
    lines = check_entry.read(path)
    entry.rules(path.stem, lines, TODAY)
    for attempt in lines:
        check(attempt)


def test_one_added_file_is_a_whole_entry(tmp_path, honest):
    as_the_workflow_checks(tmp_path, "added\tresults/exam/my-model.jsonl\n", honest)


@pytest.mark.parametrize("tamper", [lower_drag, swap_reply, other_outline])
def test_one_added_file_that_was_changed_after_the_sitting_is_turned_away(tmp_path, honest, tamper):
    line = copy.deepcopy(honest)
    tamper(line)
    with pytest.raises(entry.Rejected, match="attempt 0"):
        as_the_workflow_checks(tmp_path, "added\tresults/exam/my-model.jsonl\n", line)


def test_an_entry_that_still_brings_the_written_files_is_told_to_leave_them_out():
    files = "".join(f"modified\t{path}\n" for path in entry.WRITTEN_FROM_THE_ENTRIES)
    with pytest.raises(entry.Rejected) as turned_away:
        entry.changes("added\tresults/exam/my-model.jsonl\n" + files)
    # All of them at once: one answer has to be enough to put the pull request right.
    assert all(path in str(turned_away.value) for path in entry.WRITTEN_FROM_THE_ENTRIES)
    assert "written from the entry files after the merge" in str(turned_away.value)


@pytest.mark.parametrize(("files", "complaint"), [
    ("added\tresults/exam/my-model.jsonl\nmodified\tscripts/check_entry.py\n", "scripts/check_entry.py"),
    ("added\tresults/exam/my-model.jsonl\nmodified\t.github/workflows/board.yml\n", "board.yml"),
    ("modified\tresults/exam/claude-fable.jsonl\n", "claude-fable"),
    ("removed\tresults/exam/claude-fable.jsonl\nadded\tresults/exam/my-model.jsonl\n", "claude-fable"),
    ("renamed\tresults/exam/my-model.jsonl\n", "renamed"),
    ("added\tresults/exam/My Model.jsonl\n", "My Model"),
    ("added\tresults/exam/a.jsonl\nadded\tresults/exam/b.jsonl\n", "adds 2"),
    ("added\tresults/exam/my-model.jsonl\nmodified\tresults/exam_board.json\n", "Take results/exam_board.json out"),
    ("added\tresults/exam/my-model.jsonl\nmodified\tresults/exam_entries.json\n", "exam_entries.json"),
    ("", "adds 0"),
])
def test_a_pull_request_that_changes_anything_else_is_no_entry(files, complaint):
    with pytest.raises(entry.Rejected, match=complaint):
        entry.changes(files)


def test_the_desk_is_read_from_its_event_stream(monkeypatch):
    sent = []

    def fake_urlopen(request, timeout):
        sent.append(request)
        if request.full_url.endswith("/gradio_api/call/score"):
            return io.BytesIO(b'{"event_id": "e1"}')
        result = {"ok": True, "drag": 1.1054, "spread": 0.008, "judge": judge.VERSION, "card": "a card", "seconds": 3}
        return io.BytesIO(f"event: generating\ndata: null\n\nevent: complete\ndata: [{json.dumps(result)}]\n".encode())

    monkeypatch.setattr(entry.urllib.request, "urlopen", fake_urlopen)
    assert entry.desk("hf_secret")(KITE) == {"ok": True, "drag": 1.1054, "spread": 0.008}
    assert json.loads(sent[0].data) == {"data": [json.dumps(KITE)]}
    assert sent[0].get_header("Authorization") == "Bearer hf_secret"
    assert sent[1].full_url.endswith("/gradio_api/call/score/e1")
    entry.desk()(None)
    assert json.loads(sent[2].data) == {"data": [""]} and sent[2].get_header("Authorization") is None


@pytest.mark.parametrize(("stream", "complaint"), [
    ('event: error\ndata: {"error": "You have exceeded your ZeroGPU runs limit."}\n', "runs limit"),
    ("event: heartbeat\ndata: null\n", "without a result"),
    ('event: complete\ndata: [{"ok": true, "drag": 1.2, "judge": 1}]\n', "judge 1"),
])
def test_a_desk_that_gives_no_score_says_nothing_about_the_entry(monkeypatch, stream, complaint):
    def fake_urlopen(request, timeout):
        return io.BytesIO(b'{"event_id": "e1"}' if request.full_url.endswith("/score") else stream.encode())

    monkeypatch.setattr(entry.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(entry.DeskError, match=complaint):
        entry.desk()(KITE)


def test_an_unreachable_desk_is_a_desk_error(monkeypatch):
    def fake_urlopen(request, timeout):
        raise OSError("no route to host")

    monkeypatch.setattr(entry.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(entry.DeskError, match="could not be reached"):
        entry.desk()(KITE)
