# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Where do a processor and a graphics card part on an outline: in the flow, or in the stretch the mean is
taken over? Three outlines of one attempt sat on Kaggle are run again on both devices in the practice
judge's settings. Each device's drag history is then averaged over each device's window, which tells the
two causes apart. One JSON line per outline.

  python scripts/device_study.py >> results/device_study.jsonl

The lines without "judge" in that file are the first judge's. Its window ended on whole steps, and on the
seventh answer the two devices put its end one step apart: 0.00006 in the drag from flows that agreed to a
ten-millionth (DECISIONS.md, entry 15). The window now ends between two steps (entry 16), and the lines
this script adds are the check on that. The flows are not the same as then: the second judge also sees the
parts of these outlines that are thinner than a cell, and its tunnel has a damping stretch.
"""
import json
import sys
from pathlib import Path

import numpy as np
import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import judge, tunnel  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
DEVICES = ("cuda", "cpu")
ATTEMPT = "results/exam/gemma-4-31b-kaggle.jsonl"
# Under the first judge the devices differed by 0.00006 on the seventh answer and by 0.000007 on the third.
# The first is one of the 22 runs of that sitting on which they agreed to the sixth decimal.
ANSWERS = (1, 3, 7)


if __name__ == "__main__":
    line = json.loads((ROOT / ATTEMPT).read_text(encoding="utf-8").splitlines()[-1])
    shapes = [line["turns"][answer - 1]["points"] for answer in ANSWERS]
    runs = {device: tunnel.coefficients(Task(), shapes, judge.PRACTICE_CELLS, judge.PRACTICE_WALLS, device)
            for device in DEVICES}
    for k, answer in enumerate(ANSWERS):
        drag = {device: runs[device][0][:, k] for device in DEVICES}
        times = {device: tunnel.window(runs[device][1][:, k])[:2] for device in DEVICES}
        half = len(drag["cpu"]) // 2
        print(json.dumps({
            "designer": line["designer"], "answer": answer, "judge": judge.VERSION,
            "window": times,
            # [history][window]: the drag history of one device, averaged over the window of the other.
            "mean_of_history_over_window": {
                history: {over: tunnel.mean_between(drag[history], *times[over]) for over in DEVICES}
                for history in DEVICES
            },
            "second_half_mean": {device: float(drag[device][half:].mean()) for device in DEVICES},
            "largest_step_difference_in_second_half": float(np.abs(drag["cuda"] - drag["cpu"])[half:].max()),
        }), flush=True)
