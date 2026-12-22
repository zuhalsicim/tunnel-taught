# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""An entry of the open board is one file (DECISIONS.md, entry 58): the board and the page's data follow from the files
in results/exam, and the copies in the repository may lag behind them by open entries and by nothing else."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
READ_BY_THE_BOARD = ("results/exam_entries.json", "results/exam_rescored.jsonl", "results/exam_runs.jsonl",
                     "results/trial_official.json", "results/winners_curse.json", "scripts/exam_board.py",
                     "scripts/challenge_board.py", "web/scripts/exam-data.mjs")


def board(root: Path) -> dict[str, dict]:
    """The rows scripts/exam_board.py writes from the files under root, by designer."""
    done = subprocess.run([sys.executable, root / "scripts/exam_board.py"], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    (root / "results/exam_board.json").write_text(done.stdout, encoding="utf-8")
    return {row["designer"]: row for row in json.loads(done.stdout)["board"]}


@pytest.fixture
def repository(tmp_path):
    """The files the board is written from, in a folder of their own, with the rows this project sat. An entry
    of the open board stays out: it may have any name, also one that a test below gives to its own."""
    for name in READ_BY_THE_BOARD:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    (tmp_path / "results/exam").mkdir()
    for name in json.loads((ROOT / "results/exam_entries.json").read_text(encoding="utf-8")):
        shutil.copy(ROOT / f"results/exam/{name}.jsonl", tmp_path / f"results/exam/{name}.jsonl")
    (tmp_path / "web/src/data").mkdir(parents=True)
    return tmp_path


def enter(root: Path, name: str, by: str) -> None:
    """One more file under results/exam and nothing else, with attempts the judge of today has scored."""
    sat = (ROOT / "results/exam/qwen3.5-4b-fair-sft.jsonl").read_text(encoding="utf-8").splitlines()[:3]
    lines = [json.loads(line) | {"designer": name, "practice_device": "cpu", "entry": {"by": by, "date": "2026-12-20"}}
             for line in sat]
    (root / f"results/exam/{name}.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines),
                                                     encoding="utf-8")


def test_the_copy_in_the_repository_lacks_open_entries_at_most():
    done = subprocess.run([sys.executable, ROOT / "scripts/exam_board.py"], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    written = {row["designer"]: row for row in json.loads(done.stdout)["board"]}
    copy = {row["designer"]: row for row in json.loads(
        (ROOT / "results/exam_board.json").read_text(encoding="utf-8"))["board"]}
    own = json.loads((ROOT / "results/exam_entries.json").read_text(encoding="utf-8"))
    assert copy == {name: written.get(name) for name in copy}, "run: npm --prefix web run board-data"
    assert not (set(written) - set(copy)) & set(own), "run: npm --prefix web run board-data"


def test_one_file_gives_an_entry_its_row_and_moves_no_other(repository):
    before = board(repository)
    enter(repository, "my-model", "someone")
    enter(repository, "a-model", "another")
    after = board(repository)
    assert {name: after.pop(name)["by"] for name in ("my-model", "a-model")} == {"my-model": "someone",
                                                                                 "a-model": "another"}
    assert after == before


@pytest.mark.skipif(shutil.which("node") is None, reason="the page's data is written with Node")
def test_the_page_and_its_challenge_show_the_entry_under_its_name(repository):
    enter(repository, "my-model", "someone")
    row = board(repository)["my-model"]
    results = repository / "results"
    subprocess.run(["node", repository / "web/scripts/exam-data.mjs", results / "exam", results / "exam_rescored.jsonl",
                    results / "exam_board.json", results / "trial_official.json"], check=True, capture_output=True)
    subprocess.run([sys.executable, repository / "scripts/challenge_board.py"], check=True, capture_output=True)
    page = json.loads((repository / "web/src/data/exam.json").read_text(encoding="utf-8"))["entries"]
    shown = next(entry for entry in page if entry["id"] == "my-model")
    assert shown["name"] == "my-model" and shown["open"] is True
    ladder = json.loads((repository / "web/src/data/challenge.json").read_text(encoding="utf-8"))["designers"]
    assert {"id": "my-model", "median": row["median"], "scored": 3} in ladder
