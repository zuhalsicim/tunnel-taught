# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The official judge: several grid positions, one mean, one spread, and no score where they disagree."""
import math

import pytest

from tunnel_taught import judge, tunnel
from tunnel_taught.tunnel import Task, simulate

SMALL = Task(length=8.0, height=4.0, inlet_distance=2.0, flow_throughs=0.4)
KITE = [[-1.0, 0.1], [0.1, 0.45], [2.0, 0.0], [0.1, -0.45]]
OUTSIDE = [[-1.0, 0.1], [0.1, 0.45], [20.0, 0.0], [0.1, -0.45]]


@pytest.fixture
def any_spread(monkeypatch):
    """The tunnel of these tests is short and coarse, and its grid positions lie further apart than the
    official judge accepts for a score. A test that is about something else switches the limit off."""
    monkeypatch.setattr(judge, "AGREEMENT", math.inf)


@pytest.mark.usefixtures("any_spread")
def test_official_score_is_the_mean_over_the_grid_positions():
    result = judge.official(SMALL, [KITE], device="cpu", cells=8)[0]
    single = [simulate(SMALL, [KITE], 8, device="cpu", offset=position)[0]["drag"] for position in judge.POSITIONS]
    assert result["ok"] and result["drag_by_position"] == single
    assert math.isclose(result["drag"], sum(single) / len(single))
    assert math.isclose(result["spread"], max(single) - min(single)) and result["spread"] > 0.0


def test_no_score_where_the_grid_positions_disagree():
    # After 0.4 flow-throughs the flow is still starting up, and at 8 cells the positions are far apart.
    result = judge.official(SMALL, [KITE], device="cpu", cells=8)[0]
    single = [simulate(SMALL, [KITE], 8, device="cpu", offset=position)[0]["drag"] for position in judge.POSITIONS]
    assert max(single) - min(single) > 0.5 * sum(single) / len(single)
    assert result == {"ok": False, "error": "the grid positions disagree about this shape", "drag_by_position": single}


def test_a_spread_just_under_five_percent_of_the_mean_is_scored_and_one_just_over_is_not(monkeypatch):
    def measured(drags: list[float]) -> dict:
        runs = ({"ok": True, "drag": drag, "area": 1.0, "length": 1.0} for drag in drags)
        monkeypatch.setattr(tunnel, "simulate", lambda *args: [next(runs)])
        return judge.official(SMALL, [KITE])[0]

    # Both sets have the mean 1, so the spread is the share: 4.9 % and 5.1 %.
    under, over = [0.9755, 1.0245, 1.0, 1.0], [0.9745, 1.0255, 1.0, 1.0]
    within, beyond = measured(under), measured(over)
    assert within["ok"] and within["drag"] == pytest.approx(1.0) and within["spread"] == pytest.approx(0.049)
    assert not beyond["ok"] and beyond["drag_by_position"] == over and "drag" not in beyond


@pytest.mark.usefixtures("any_spread")
def test_official_judge_refuses_what_a_single_run_refuses():
    refused, scored = judge.official(SMALL, [OUTSIDE, None], device="cpu", cells=8)
    assert not refused["ok"] and "error" in refused and scored["ok"]


def test_practice_judge_is_one_run_of_the_page_tunnel():
    result = judge.practice(SMALL, [KITE], device="cpu")[0]
    single = simulate(SMALL, [KITE], judge.PRACTICE_CELLS, judge.PRACTICE_WALLS, device="cpu")[0]
    assert result["ok"] and result == single and result["walls"] == "staircase"
