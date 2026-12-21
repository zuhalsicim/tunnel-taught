# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The official ladder of the page's challenge, written from the files in results/.

  uv run python scripts/challenge_board.py         writes web/src/data/challenge.json

A visitor who gets an official score for a drawn shape is placed among numbers of the same judge: the
median official drag of every designer with a scored attempt (results/exam_board.json, as
scripts/exam_board.py wrote it), the bare cargo (results/trial_official.json) and the winner of the long
search after all its tries (results/winners_curse.json, DECISIONS.md entry 10). The names of the designers
are those of web/src/data/exam.json; this file carries their ids only.
tests/test_challenge_board.py checks that the committed file is what this script writes.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "web/src/data/challenge.json"


def challenge(board: dict, official: dict, search: dict) -> dict:
    """The ladder from the three result files, read as JSON."""
    settings = official["judge"]
    if (search["fine"], search["offsets"]) != ({"n": settings["cells"], "walls": settings["walls"]},
                                               settings["positions"]):
        raise ValueError("the search's winner was scored on other official settings than the bare cargo")
    tries = str(search["tries"])
    winner = search["winners"][tries]
    cargo = official["entries"]["cargo"]
    return {
        "judge": board["judge"],
        "bare": {"official": cargo["drag"]},
        # The page's tunnel is the practice judge with the body at the first position on the grid, the
        # position whose drag the search went by.
        "search": {"tries": search["tries"], "practice": round(winner["coarse"], 6),
                   "official": round(winner["fine_mean"], 6)},
        "designers": [{"id": row["designer"], "median": row["median"], "scored": row["scored"]}
                      for row in board["board"] if row["scored"]],
    }


def written() -> str:
    """The file as this script writes it: one designer per line, so its diffs stay small."""
    ladder = challenge(*(json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))
                         for name in ("exam_board.json", "trial_official.json", "winners_curse.json")))
    head = {key: value for key, value in ladder.items() if key != "designers"}
    lines = [json.dumps(head)[:-1] + ', "designers": [']
    lines += [" " + json.dumps(row) + "," for row in ladder["designers"]]
    lines[-1] = lines[-1].rstrip(",")
    lines.append("]}")
    return chr(10).join(lines) + chr(10)


if __name__ == "__main__":
    TARGET.write_text(written(), encoding="utf-8", newline=chr(10))
    print(f"wrote {TARGET.relative_to(ROOT)}")
