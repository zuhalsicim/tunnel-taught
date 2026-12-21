# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The page's challenge places a visitor among the numbers of results/, never among numbers typed by hand."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("challenge_board", ROOT / "scripts/challenge_board.py")
challenge_board = importlib.util.module_from_spec(spec)
spec.loader.exec_module(challenge_board)


def test_the_page_carries_the_ladder_the_script_writes_from_the_results() -> None:
    committed = challenge_board.TARGET.read_text(encoding="utf-8")
    assert committed == challenge_board.written(), "run: uv run python scripts/challenge_board.py"


def test_the_ladder_holds_every_scored_designer_of_the_board_in_its_order() -> None:
    board = json.loads((ROOT / "results/exam_board.json").read_text(encoding="utf-8"))
    ladder = json.loads(challenge_board.TARGET.read_text(encoding="utf-8"))
    scored = [row for row in board["board"] if row["scored"]]
    assert [row["id"] for row in ladder["designers"]] == [row["designer"] for row in scored]
    assert [row["median"] for row in ladder["designers"]] == sorted(row["median"] for row in scored)


def test_official_numbers_of_two_settings_are_not_put_on_one_ladder() -> None:
    read = {name: json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))
            for name in ("exam_board.json", "trial_official.json", "winners_curse.json")}
    read["winners_curse.json"]["fine"]["n"] = 48
    with pytest.raises(ValueError, match="settings"):
        challenge_board.challenge(read["exam_board.json"], read["trial_official.json"], read["winners_curse.json"])
