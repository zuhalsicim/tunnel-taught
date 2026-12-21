# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Answers nobody wrote by hand. Whatever a designer sends, the exam has to read it or refuse it.

Hypothesis makes up the answers. Each test states a rule in its own words and checks the code against it,
so a mistake in the parser cannot hide behind the same mistake in the test."""
import json
import math
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tunnel_taught import designers, entry, exam, geometry, tasks
from tunnel_taught.tasks import Task

# A numpy warning counts as a failure: an overflow in the geometry must be one the code has thought about.
pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")

# How long an example with arrays takes depends on the machine, so those tests set no time limit per
# example. The one test about time measures it itself.
unhurried = settings(deadline=None)

TASK = Task()
LIMITED = Task(max_length=4.0, max_area=2.0)

# Numbers as JSON can carry them: among them NaN, the infinities and integers too large for a float.
numbers = st.one_of(st.integers(), st.floats(), st.integers(min_value=-(10**400), max_value=10**400))
# The pieces a careless or hostile answer is made of. "12" matters: indexing it gives two digits.
scalars = st.one_of(st.none(), st.booleans(), numbers, st.text(max_size=5), st.sampled_from(["12", "1.5", "nan"]))
# No key is called "points", so the only outline in an answer is the one the test puts there.
keys = st.text(max_size=5).filter(lambda key: key != "points")
values = st.recursive(scalars, lambda inner: st.lists(inner, max_size=4) | st.dictionaries(keys, inner, max_size=3),
                      max_leaves=12)
in_box = st.tuples(st.floats(TASK.x_min, TASK.x_max), st.floats(-TASK.y_max, TASK.y_max)).map(list)
outlines = st.lists(in_box, min_size=3, max_size=TASK.max_vertices)
# What an answer's "points" can hold: any value, a list of pairs of anything, or a real outline.
candidates = st.one_of(values, st.lists(st.lists(scalars, min_size=2, max_size=2), max_size=6), outlines)
prose = st.text(max_size=40).filter(lambda text: "{" not in text)


def is_coordinate(value: object) -> bool:
    """The rule in words: a JSON number that a float can hold. true and false are not numbers."""
    return type(value) in (int, float) and abs(value) <= sys.float_info.max


def is_outline(value: object) -> bool:
    return isinstance(value, list) and all(
        isinstance(point, list) and len(point) == 2 and all(map(is_coordinate, point)) for point in value)


@given(st.text() | st.text(alphabet='{}[]":,points 0123456789.-eE\n', max_size=200))
def test_any_text_is_read_or_refused(text):
    points = tasks.read_answer(text)
    assert points is None or is_outline(points)


@given(prose, candidates, prose)
def test_an_outline_is_read_exactly_when_every_point_is_two_numbers(before, value, after):
    read = tasks.read_answer(before + json.dumps({"points": value}) + after)
    if is_outline(value):
        assert read == [[float(x), float(y)] for x, y in value]
    else:
        assert read is None


@settings(deadline=None, max_examples=40)
@given(st.integers(1, 100_000), st.sampled_from(["[", '{"":', '{"points":', '{"a":[', '{"points":[[']))
def test_deep_nesting_is_refused_in_bounded_time(depth, opening):
    # Before the limit on what is read, 8,000 levels took 3 s and 32,000 levels ended in a RecursionError.
    start = time.perf_counter()
    assert tasks.read_answer(opening * depth) is None
    assert time.perf_counter() - start < 5.0  # under a second on a laptop


def test_only_the_end_of_a_long_answer_is_read():
    answer = '{"points": [[0, 0], [1, 0], [0, 1]]}'
    padding = " " * tasks.ANSWER_CHARACTERS
    assert tasks.read_answer('{"points": [[5, 5], [6, 5], [5, 6]]}' + padding + answer)[0] == [0.0, 0.0]
    assert tasks.read_answer(answer + padding) is None


@given(st.binary(min_size=1, max_size=200))  # an empty file is no answer yet: the desk waits for its text
def test_a_file_of_any_bytes_on_the_desk_is_an_answer_like_any_other(content):
    with tempfile.TemporaryDirectory() as folder:
        at_desk = designers.desk(Path(folder) / "desk", look=0.0)
        (Path(folder) / "desk" / "answer-1.txt").write_bytes(content)
        reply = at_desk(TASK, "the paper", [])
    points = tasks.read_answer(reply)
    assert points is None or is_outline(points)


@given(candidates)
def test_the_rules_judge_any_value(value):
    for task in (TASK, LIMITED):
        error = geometry.check(task, value)
        assert error is None or isinstance(error, str)
        if error is None:
            assert is_outline(value) and 3 <= len(value) <= task.max_vertices


@unhurried
@given(outlines.filter(lambda points: geometry.check(TASK, points) is None))
def test_an_allowed_outline_gives_a_body_with_the_cargo_in_it_and_a_wall_on_every_link(points):
    cells = 12
    solid = geometry.rasterise(TASK, points, cells)
    assert (solid | ~geometry.rasterise(TASK, None, cells)).all()  # nothing takes the cargo away
    q = geometry.wall_distances(TASK, points, cells, solid)
    assert np.isfinite(q).all() and (q >= 0.0).all() and (q <= 1.0).all()
    assert not (q > 0.0)[:, solid].any()  # a solid cell has no links
    for d in range(1, 9):
        assert (q[d - 1] > 0.0)[~solid & geometry.neighbour(solid, d)].all()  # a wall on every link into the body
        # A link between two fluid cells is cut by the outline for both of them or for neither.
        between_fluid = ~solid & geometry.neighbour(~solid, d)
        from_there = geometry.neighbour(q[geometry.OPP[d] - 1] > 0.0, d)
        assert ((q[d - 1] > 0.0) == from_there)[between_fluid].all()


@st.composite
def convex_outlines(draw):
    """Corners on an ellipse, in order: a convex outline whose inside can be worked out a second way."""
    # Whole tenths of a degree: two corners are then never the same point, so no edge has length zero.
    tenths = sorted(draw(st.lists(st.integers(0, 3599), min_size=3, max_size=12, unique=True)))
    cx, cy = draw(st.floats(-1.0, 6.0)), draw(st.floats(-0.8, 0.8))
    a, b = draw(st.floats(0.2, 2.0)), draw(st.floats(0.2, 1.0))
    return [[cx + a * math.cos(math.radians(tenth / 10)), cy + b * math.sin(math.radians(tenth / 10))]
            for tenth in tenths]


@st.composite
def walked_back(draw):
    """A path with corners on whole hundredths, walked to its end and back: a body without any thickness."""
    corners = draw(st.lists(st.tuples(st.integers(-300, 900), st.integers(-200, 200)),
                            min_size=3, max_size=12, unique=True))
    path = [[x / 100, y / 100] for x, y in corners]
    return path + path[-2:0:-1]


@given(walked_back())
def test_a_path_walked_out_and_back_is_refused(points):
    assert "needs a thickness" in geometry.check(TASK, points)


@given(convex_outlines())
def test_no_two_edges_of_a_convex_outline_lie_on_each_other(points):
    assert geometry.edges_on_each_other(points) is None


def side(points, px, py):
    """For every edge, on which side of it each position lies (positive: left) and how far from its line."""
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1], strict=True):
        yield ((x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)) / math.hypot(x2 - x1, y2 - y1)


@unhurried
@given(convex_outlines())
def test_inside_a_convex_outline_means_left_of_every_edge(points):
    px, py = np.meshgrid(*geometry.cell_centres(TASK, 12))
    distances = np.stack(list(side(points, px, py)))
    clear = np.abs(distances).min(axis=0) > 1e-9  # a centre on an edge may fall either way
    expected = (distances > 0.0).all(axis=0) | (px**2 + py**2 < 0.25)
    assert (geometry.inside(TASK, points, px, py) == expected)[clear].all()


@unhurried
@given(convex_outlines())
def test_the_measured_area_of_a_convex_outline_is_its_true_area(points):
    alone = Task(cargos=())
    xs, ys = np.array(points).T
    true = 0.5 * abs(float(np.dot(xs, np.roll(ys, -1)) - np.dot(ys, np.roll(xs, -1))))
    edge = float(np.hypot(np.roll(xs, -1) - xs, np.roll(ys, -1) - ys).sum())
    # A sample square is counted wrongly only where the outline runs through it, and a piece of outline
    # one step long touches at most four squares.
    step = geometry.AREA_STEP
    assert abs(geometry.body_area(alone, points) - true) <= 4.0 * (edge / step + 1.0) * step * step


@unhurried
@given(st.lists(prose | candidates.map(lambda value: json.dumps({"points": value})), min_size=1, max_size=16))
def test_an_attempt_of_refused_answers_ends_without_a_score(replies):
    # Answers that would start a tunnel run are left out: this is about the answers the exam turns away.
    replies = [reply for reply in replies
               if (points := tasks.read_answer(reply)) is None or geometry.check(TASK, points)]
    if not replies:
        return
    record = exam.sit(TASK, lambda task, paper, turns: replies[len(turns) % len(replies)])
    assert not record["ok"] and record["runs"] == 0 and record["answers"] == 2 * exam.BUDGET


# An entry of the open board with every field in its place, before one of them is replaced by anything.
ENTRY_LINE = {"designer": "my-model", "task": 0, "attempt": 0, "seconds": 1.0, "practice_device": "cpu",
              "entry": {"by": "someone", "date": entry.OPENED.isoformat()}, "judge": 2,
              "turns": [{"reply": "{}", "feedback": "No outline found."}]}
entry_fields = st.sampled_from([*ENTRY_LINE, "reply", "by", "date"])


@given(st.lists(st.one_of(values, st.tuples(entry_fields, values)), max_size=4))
def test_the_rules_of_the_open_board_judge_any_file(pieces):
    """Whatever a file holds, the rules let it through or say why not, and never fail in another way."""
    lines = []
    for piece in pieces:
        if not isinstance(piece, tuple):
            lines.append(piece)
            continue
        field, value = piece
        line = json.loads(json.dumps(ENTRY_LINE))
        if field in ("by", "date"):
            line["entry"][field] = value
        elif field == "reply":
            line["turns"][0]["reply"] = value
        else:
            line[field] = value
        lines.append(line)
    try:
        entry.rules("my-model", lines, entry.OPENED)
    except entry.Rejected:
        return
    assert all(line["designer"] == "my-model" and line["practice_device"] == "cpu" for line in lines)


@given(st.text())
def test_any_list_of_changes_is_an_entry_or_turned_away(diff):
    try:
        path = entry.changes(diff)
    except entry.Rejected:
        return
    assert path.startswith("results/exam/") and "/" not in path.removeprefix("results/exam/")
