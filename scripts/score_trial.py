# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Scores the shapes of the first trial (results/trial_shapes.json) with the official judge.

  python scripts/score_trial.py > results/trial_official.json
"""
import json
import sys
from pathlib import Path

import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import judge  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING

if __name__ == "__main__":
    entries = json.loads((ROOT / "results/trial_shapes.json").read_text(encoding="utf-8"))["entries"]
    scores = judge.official(Task(), [entry["points"] for entry in entries])
    print(json.dumps({
        "judge": {"cells": judge.OFFICIAL_CELLS, "walls": "curved", "positions": judge.POSITIONS},
        "entries": {entry["id"]: {"drag": round(score["drag"], 4), "spread": round(score["spread"], 4),
                                  "drag_by_position": [round(d, 4) for d in score["drag_by_position"]]}
                    for entry, score in zip(entries, scores, strict=True)},
    }, indent=1))
