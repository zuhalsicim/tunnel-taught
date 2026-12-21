# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The exam: runs are counted, refused answers are free, the best practice run gets the official score."""
import io
import json
import math
import os
import threading
from pathlib import Path

import pytest

from tunnel_taught import designers, exam, geometry, judge, tasks
from tunnel_taught.tunnel import Task

SMALL = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.4)
KITE = [[-1.0, 0.1], [0.1, 0.45], [2.0, 0.0], [0.1, -0.45]]
BLUNT = [[-0.6, 0.0], [0.0, 0.6], [0.6, 0.0], [0.0, -0.6]]
OUTSIDE = [[-1.0, 0.1], [0.1, 0.45], [20.0, 0.0], [0.1, -0.45]]


@pytest.fixture(autouse=True)
def any_spread(monkeypatch):
    """The tunnel of these tests is short and coarse, and its grid positions lie further apart than the
    official judge accepts for a score. These tests are about the exam around the judge."""
    monkeypatch.setattr(judge, "AGREEMENT", math.inf)


def scripted(replies: list[str]) -> exam.Designer:
    """A designer that reads its answers from a list, and repeats the last one."""
    return lambda task, paper, turns: replies[min(len(turns), len(replies) - 1)]


def answer(points: list) -> str:
    return json.dumps({"points": points})


def test_refused_answers_are_free_and_the_best_practice_run_is_scored_officially():
    replies = ["I would make it pointed.", answer(OUTSIDE), answer(BLUNT), answer(KITE)]
    result = exam.sit(SMALL, scripted(replies), budget=2, device="cpu", official_cells=8)
    assert result["ok"] and result["runs"] == 2 and result["answers"] == 4
    first, second, third, fourth = result["turns"]
    assert first["points"] is None and "No outline found" in first["feedback"] and "Runs left: 2" in first["feedback"]
    assert not second["result"]["ok"] and "cost no run" in second["feedback"]
    assert "Runs left: 1" in third["feedback"] and "Runs left: 0" in fourth["feedback"]
    drags = {"blunt": third["result"]["drag"], "kite": fourth["result"]["drag"]}
    best = min(drags, key=drags.get)
    assert result["points"] == {"blunt": BLUNT, "kite": KITE}[best] and result["practice_drag"] == drags[best]
    official = judge.official(SMALL, [result["points"], None], device="cpu", cells=8)
    assert result["drag"] == official[0]["drag"] and result["bare_drag"] == official[1]["drag"]


def test_an_unstable_run_costs_a_run_and_an_attempt_of_them_has_no_score():
    storm = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=4.0, wind_speed=0.4, reynolds=1e6)
    result = exam.sit(storm, scripted([answer(OUTSIDE), answer(KITE)]), budget=2, device="cpu", official_cells=8)
    assert result["runs"] == 2 and result["answers"] == 3
    assert [turn["feedback"].split(". ")[-2:] for turn in result["turns"][1:]] == [
        ["That cost a run", "Runs left: 1."], ["That cost a run", "Runs left: 0."]]
    assert all(turn["result"]["unstable"] and turn["feedback"].startswith("No drag: ") for turn in result["turns"][1:])
    assert not result["ok"] and result["error"] == "no valid outline"


@pytest.mark.parametrize("lost", [
    {"ok": False, "unstable": True, "error": "the flow became unstable for this shape"},
    {"ok": False, "error": "the grid positions disagree about this shape", "drag_by_position": [9.0, 42.9, 40.0, 44.3]},
])
def test_an_attempt_that_the_official_judge_gives_no_drag_has_no_score_and_keeps_its_outline(monkeypatch, lost):
    practised = exam.practise(SMALL, scripted([answer(KITE)]), budget=1, device="cpu")
    monkeypatch.setattr(judge, "official", lambda *args, **kwargs: [lost])
    result = exam.score(SMALL, practised, device="cpu", official_cells=8)
    assert not result["ok"] and "drag" not in result and lost.items() <= result.items()
    assert result["points"] == KITE and result["judge"] == judge.VERSION and result["runs"] == 1


def test_a_task_whose_bare_cargo_gets_no_drag_stops_the_run_and_says_why(monkeypatch):
    disagree = {"ok": False, "error": "the grid positions disagree about this shape"}
    monkeypatch.setattr(judge, "official", lambda *args, **kwargs: [disagree])
    unseen = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.3)  # the answer is remembered per task
    with pytest.raises(RuntimeError, match="bare cargo.*grid positions disagree"):
        exam.bare_cargo(unseen, "cpu", 8)


def test_an_attempt_that_breaks_off_leaves_its_answers_with_the_caller():
    def breaking(task, paper, turns):
        if len(turns) == 2:
            raise OSError("the line dropped")
        return answer(KITE)

    turns = []
    with pytest.raises(OSError, match="the line dropped"):
        exam.sit(SMALL, breaking, budget=3, device="cpu", official_cells=8, turns=turns)
    assert [turn.points for turn in turns] == [KITE, KITE] and all(turn.result["ok"] for turn in turns)
    with pytest.raises(ValueError, match="must be empty, and it holds 2"):  # the next attempt needs its own list
        exam.sit(SMALL, scripted([answer(KITE)]), budget=3, device="cpu", official_cells=8, turns=turns)


def elsewhere(replies: list[str], budget: int) -> dict:
    """The practice half of an attempt as it arrives from another machine: through JSON."""
    return json.loads(json.dumps(exam.practise(SMALL, scripted(replies), budget=budget, device="cpu")))


def test_an_attempt_sat_elsewhere_and_run_again_here_scores_as_if_it_had_been_sat_here():
    replies = ["I would make it pointed.", answer(OUTSIDE), answer(BLUNT), answer(KITE)]
    again = exam.replay(SMALL, elsewhere(replies, budget=2), budget=2, device="cpu")
    sat_here = exam.sit(SMALL, scripted(replies), budget=2, device="cpu", official_cells=8)
    assert exam.score(SMALL, again, device="cpu", official_cells=8) == sat_here


def better_drag(record: dict) -> None:
    told = record["turns"][0]["feedback"]
    record["turns"][0]["feedback"] = told.replace("Drag ", "Drag 0", 1)


@pytest.mark.parametrize(("change", "complaint"), [
    (better_drag, "answer 1 was told"),
    (lambda record: (better_drag(record), record["turns"].pop()), "answer 1 was told"),
    (lambda record: record["turns"].pop(), "the record ends after 1 answers"),
    (lambda record: record["turns"].append(record["turns"][-1]), "the record holds 3 answers"),
])
def test_a_record_that_this_machine_does_not_confirm_is_turned_away(change, complaint):
    record = elsewhere([answer(BLUNT), answer(KITE)], budget=2)
    change(record)
    with pytest.raises(ValueError, match=complaint):
        exam.replay(SMALL, record, budget=2, device="cpu")


def test_a_designer_that_never_answers_properly_is_stopped():
    result = exam.sit(SMALL, scripted(["no idea"]), budget=3, device="cpu", official_cells=8)
    assert not result["ok"] and result["runs"] == 0 and result["answers"] == 6


def test_the_paper_states_the_rules_of_the_exam():
    text = exam.paper(Task(), budget=5)
    assert tasks.describe(Task()) in text and "5 tunnel runs" in text and "costs no run" in text
    assert "unstable gives no drag and still costs a run" in text
    assert "No two edges of it may lie on each other" in text


def test_random_search_draws_valid_outlines_and_repeats_for_a_seed():
    task = Task()
    one, two, other = designers.random_search(7), designers.random_search(7), designers.random_search(8)
    drawn = [one(task, "", []) for _ in range(20)]
    assert drawn == [two(task, "", []) for _ in range(20)] and drawn[0] != other(task, "", [])
    assert all(geometry.check(task, tasks.read_answer(reply)) is None for reply in drawn)


def test_a_chat_model_is_sent_the_paper_and_the_turns_in_order(monkeypatch):
    sent = {}

    def fake_urlopen(request, timeout):
        sent.update(json.loads(request.data), url=request.full_url, key=request.get_header("Authorization"))
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": answer(KITE)}}]}).encode())

    monkeypatch.setattr(designers.STAY, "open", fake_urlopen)
    turn = exam.Turn(reply="", points=None, result=None, feedback="No outline found.")
    model = designers.chat_model("https://example.test/v1/chat/completions", "some-model", "secret")
    reply = model(Task(), "PAPER", [turn])
    assert tasks.read_answer(reply) == KITE and sent["model"] == "some-model" and sent["key"] == "Bearer secret"
    assert "max_tokens" not in sent and "reasoning_effort" not in sent
    assert sent["messages"] == [{"role": "user", "content": "PAPER"}, {"role": "assistant", "content": "(no answer)"},
                                {"role": "user", "content": "No outline found."}]
    limited = designers.chat_model("https://example.test/v1/chat/completions", "some-model", "secret", max_tokens=900)
    limited(Task(), "PAPER", [])
    assert sent["max_tokens"] == 900
    sent.clear()
    shorter = designers.chat_model("https://example.test/v1/chat/completions", "some-model", "secret", effort="medium")
    shorter(Task(), "PAPER", [])
    assert sent["reasoning_effort"] == "medium" and "max_tokens" not in sent


def test_a_chat_model_that_only_thought_has_given_no_answer(monkeypatch):
    def fake_urlopen(request, timeout):
        thought = {"finish_reason": "length", "message": {"role": "assistant", "reasoning": "Let me think."}}
        return io.BytesIO(json.dumps({"choices": [thought]}).encode())

    monkeypatch.setattr(designers.STAY, "open", fake_urlopen)
    model = designers.chat_model("https://example.test/v1/chat/completions", "some-model", "secret")
    assert model(Task(), "PAPER", []) == ""


def test_a_chat_model_tries_again_when_the_endpoint_is_busy_or_the_line_drops(monkeypatch):
    busy = designers.urllib.error.HTTPError("https://example.test", 429, "Too Many Requests", None, None)
    failures = [busy, designers.urllib.error.URLError("no connection"), TimeoutError("no answer")]

    def fake_urlopen(request, timeout):
        if failures:
            raise failures.pop(0)
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": answer(KITE)}}]}).encode())

    monkeypatch.setattr(designers.STAY, "open", fake_urlopen)
    monkeypatch.setattr(designers, "WAIT", 0.0)
    model = designers.chat_model("https://example.test/v1/chat/completions", "some-model", "secret")
    assert tasks.read_answer(model(Task(), "PAPER", [])) == KITE and not failures


def test_a_chat_model_gives_up_on_a_refused_key(monkeypatch):
    def fake_urlopen(request, timeout):
        raise designers.urllib.error.HTTPError("https://example.test", 401, "Unauthorized", None, None)

    monkeypatch.setattr(designers.STAY, "open", fake_urlopen)
    model = designers.chat_model("https://example.test/v1/chat/completions", "some-model", "wrong")
    with pytest.raises(designers.urllib.error.HTTPError):
        model(Task(), "PAPER", [])


def test_a_chat_model_does_not_follow_a_redirect_with_its_key():
    # A redirect would carry the Authorization header to the address the endpoint names.
    handlers = [handler for handler in designers.STAY.handlers
                if isinstance(handler, designers.urllib.request.HTTPRedirectHandler)]
    request = designers.urllib.request.Request("https://example.test/v1", b"{}", {"Authorization": "Bearer key"})
    assert handlers and all(handler.redirect_request(request, None, 302, "Found", {}, "http://elsewhere.test/")
                            is None for handler in handlers)


def test_a_designer_at_a_desk_gets_its_questions_as_files_and_answers_with_files(tmp_path):
    at_desk = designers.desk(tmp_path / "attempt-0", look=0.01)
    folder = tmp_path / "attempt-0"
    (folder / "answer-1.txt").write_text(answer(KITE), encoding="utf-8")
    assert tasks.read_answer(at_desk(Task(), "PAPER", [])) == KITE
    assert (folder / "question-1.txt").read_text(encoding="utf-8") == "PAPER"
    turn = exam.Turn(reply=answer(KITE), points=KITE, result=None, feedback="Drag 1.2000. Runs left: 7.")
    (folder / "answer-2.txt").write_text("a second thought", encoding="utf-8")
    assert at_desk(Task(), "PAPER", [turn]) == "a second thought"
    assert (folder / "question-2.txt").read_text(encoding="utf-8") == "Drag 1.2000. Runs left: 7."


def test_an_answer_file_is_read_once_its_text_is_in_it(tmp_path):
    at_desk = designers.desk(tmp_path / "desk", look=0.05)
    file = tmp_path / "desk" / "answer-1.txt"
    file.write_text("", encoding="utf-8")  # an editor creates the file first and fills it later
    later = threading.Timer(0.3, lambda: file.write_text(answer(KITE), encoding="utf-8"))
    later.start()
    assert tasks.read_answer(at_desk(Task(), "PAPER", [])) == KITE
    later.join()


def test_an_answer_taken_away_before_it_is_read_is_waited_for_again(tmp_path, monkeypatch):
    at_desk = designers.desk(tmp_path / "desk", look=0.01)
    (tmp_path / "desk" / "answer-1.txt").write_text(answer(KITE), encoding="utf-8")
    opened, gone = Path.open, iter([FileNotFoundError("taken away")])

    def open_once_too_late(self, *args, **kwargs):
        if self.name == "answer-1.txt":
            for error in gone:
                raise error
        return opened(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_once_too_late)
    assert tasks.read_answer(at_desk(Task(), "PAPER", [])) == KITE


@pytest.mark.parametrize("link", [os.symlink, os.link])
def test_another_file_under_the_name_of_an_answer_is_not_read(tmp_path, link):
    private = tmp_path / "private.txt"
    private.write_text(answer(BLUNT), encoding="utf-8")
    at_desk = designers.desk(tmp_path / "desk", look=0.05)
    file = tmp_path / "desk" / "answer-1.txt"
    try:
        link(private, file)
    except OSError:
        pytest.skip("this account may not make such a link")

    def write_an_answer_of_its_own():
        file.unlink()
        file.write_text(answer(KITE), encoding="utf-8")

    later = threading.Timer(0.4, write_an_answer_of_its_own)
    later.start()
    assert tasks.read_answer(at_desk(Task(), "PAPER", [])) == KITE
    later.join()


def test_a_question_is_not_written_through_a_name_that_is_taken(tmp_path):
    kept = tmp_path / "kept.txt"
    kept.write_text("kept", encoding="utf-8")
    at_desk = designers.desk(tmp_path / "desk")
    os.link(kept, tmp_path / "desk" / "question-1.txt")  # a second name of a file outside the desk
    with pytest.raises(FileExistsError):
        at_desk(Task(), "PAPER", [])
    assert kept.read_text(encoding="utf-8") == "kept"


def test_of_an_answer_longer_than_the_exam_looks_at_the_end_is_read(tmp_path):
    at_desk = designers.desk(tmp_path / "desk", look=0.01)
    padding = "x" * (2 * designers.ANSWER_BYTES)
    (tmp_path / "desk" / "answer-1.txt").write_text(padding + answer(KITE), encoding="utf-8")
    reply = at_desk(Task(), "PAPER", [])
    assert len(reply) == designers.ANSWER_BYTES and tasks.read_answer(reply) == KITE


def test_a_desk_can_end_its_attempt(tmp_path):
    at_desk = designers.desk(tmp_path / "desk", look=0.01)
    (tmp_path / "desk" / "answer-1.txt").write_text(answer(KITE), encoding="utf-8")
    assert tasks.read_answer(at_desk(Task(), "PAPER", [])) == KITE
    (tmp_path / "desk" / "stopped.txt").write_text("the app broke down\n", encoding="utf-8")
    turn = exam.Turn(reply=answer(KITE), points=KITE, result=None, feedback="Drag 1.2000. Runs left: 7.")
    with pytest.raises(designers.Stopped, match="^stopped at the desk: the app broke down$"):
        at_desk(Task(), "PAPER", [turn])
    assert (tmp_path / "desk" / "question-2.txt").exists()  # the question was put down before the stop


def test_a_link_under_the_name_of_the_stop_file_does_not_stop(tmp_path):
    reason = tmp_path / "reason.txt"
    reason.write_text("not the desk's", encoding="utf-8")
    at_desk = designers.desk(tmp_path / "desk", look=0.01)
    try:
        os.link(reason, tmp_path / "desk" / "stopped.txt")
    except OSError:
        pytest.skip("this account may not make such a link")
    (tmp_path / "desk" / "answer-1.txt").write_text(answer(KITE), encoding="utf-8")
    assert tasks.read_answer(at_desk(Task(), "PAPER", [])) == KITE


def test_a_desk_that_is_already_there_is_turned_away(tmp_path):
    designers.desk(tmp_path / "desk")  # the first run takes the desk, also before any answer is on it
    with pytest.raises(FileExistsError):
        designers.desk(tmp_path / "desk")


def sat(drag: float, practice: list[float], refused: int = 0) -> dict:
    """A record as `sit` writes it: the official drag, the practice runs in order, answers that did not count."""
    turns = [{"result": None}] * refused + [{"result": {"ok": True, "drag": run}} for run in practice]
    return {"ok": True, "drag": drag, "bare_drag": 2.0, "practice_drag": min(practice), "runs": len(practice),
            "answers": len(turns), "turns": turns}


def test_the_board_ranks_by_median_drag_and_puts_a_designer_without_a_score_last():
    nothing = {"ok": False, "error": "no valid outline", "runs": 0, "answers": 4, "turns": [{"result": None}] * 4}
    steady, lucky, silent = exam.board({
        "silent": [nothing],
        "lucky": [sat(1.0, [1.2]), sat(3.0, [3.0]), nothing],
        "steady": [sat(1.5, [2.0, 1.6]), sat(1.7, [1.8, 1.8]), sat(1.6, [2.0, 1.0], refused=3)],
    })
    assert (steady["designer"], steady["attempts"], steady["scored"], steady["refused"]) == ("steady", 3, 3, 1)
    assert (steady["best"], steady["median"], steady["worst"]) == (1.5, 1.6, 1.7)
    assert steady["saved"] == pytest.approx(0.2) and (steady["first_run"], steady["best_run"]) == (2.0, 1.6)
    assert (lucky["designer"], lucky["scored"], lucky["median"]) == ("lucky", 2, 2.0)
    assert lucky["saved"] == pytest.approx(0.0) and lucky["refused"] == pytest.approx(4 / 3)
    assert silent == {"designer": "silent", "attempts": 1, "scored": 0, "refused": 4}



def run(drag: float | None, practice: float = 1.0, bare: float = 1.5) -> dict:
    """A line of scripts/runs_against_bare.py: the official drag of one run, None for a flow it lost."""
    if drag is None:
        return {"ok": False, "error": "unstable", "practice_again": practice}
    return {"ok": True, "drag": drag, "bare_drag": bare, "worse": drag > bare, "practice_again": practice}


def test_every_finished_run_is_counted_against_the_bare_cargo_and_a_half_measured_designer_is_refused():
    shape = [[-1.0, 0.0], [0.0, 1.0], [1.0, 0.0]]
    kept = [[-2.0, 0.0], [0.0, 1.0], [2.0, 0.0]]
    record = {"attempt": 0, "ok": True, "points": kept, "turns": [
        {"points": shape, "result": {"ok": True, "drag": 1.2}},
        {"points": None, "result": None},  # no outline: no run
        {"points": shape, "result": {"ok": False, "error": "unstable"}},  # the practice flow broke: no run
        {"points": kept, "result": {"ok": True, "drag": 1.0}},
        {"points": shape, "result": {"ok": True, "drag": 1.6}},
    ]}
    assert [turn for turn, _ in exam.finished_runs(record)] == [0, 3, 4]
    measured = {(0, 0): run(1.6, practice=2.0), (0, 3): run(0.99), (0, 4): run(None)}
    row = exam.against_bare([record], measured)
    assert (row["worse_runs"], row["measured_runs"]) == (1, 2)
    assert row["gap_kept"] == pytest.approx(-0.01) and row["gap_all"] == pytest.approx((-0.2 - 0.01) / 2)
    assert exam.against_bare([record], {}) == {}
    again = record | {"attempt": 1, "turns": record["turns"] + [{"points": kept, "result": {"ok": True, "drag": 1.0}}]}
    lines = measured | {(1, turn): line for (_, turn), line in measured.items()} | {(1, 5): run(0.5)}
    assert exam.against_bare([again], lines)["gap_kept"] == pytest.approx(-0.01)  # the first of the two counts
    with pytest.raises(ValueError, match="1 of 3"):
        exam.against_bare([record], {key: line for key, line in measured.items() if key != (0, 4)})
