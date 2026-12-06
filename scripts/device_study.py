"""Where do a processor and a graphics card part on an outline: in the flow, or in the steps the mean is
taken over? Three outlines of one attempt sat on Kaggle are run again on both devices in the practice
judge's settings. Each device's drag history is then averaged over each device's window, which tells the
two causes apart. One JSON line per outline (DECISIONS.md, entry 15).

  python scripts/device_study.py > results/device_study.jsonl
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
# In the sitting the devices differed by 0.00006 on the seventh answer and by 0.000007 on the third. The
# first is one of the 22 runs of that sitting on which they agreed to the sixth decimal.
ANSWERS = (1, 3, 7)


if __name__ == "__main__":
    line = json.loads((ROOT / ATTEMPT).read_text(encoding="utf-8").splitlines()[-1])
    shapes = [line["turns"][answer - 1]["points"] for answer in ANSWERS]
    runs = {device: tunnel.coefficients(Task(), shapes, judge.PRACTICE_CELLS, judge.PRACTICE_WALLS, device)
            for device in DEVICES}
    for k, answer in enumerate(ANSWERS):
        drag = {device: runs[device][0][:, k] for device in DEVICES}
        lift = {device: runs[device][1][:, k] for device in DEVICES}
        steps = {device: tunnel.window(lift[device])[:2] for device in DEVICES}
        half = len(drag["cpu"]) // 2
        first, last = sorted(steps[device][1] for device in DEVICES)
        inside = drag["cpu"][slice(*steps["cpu"])]
        print(json.dumps({
            "designer": line["designer"], "answer": answer,
            "told_on_kaggle": line["turns"][answer - 1]["result"]["drag"],
            "window": steps,
            # [history][window]: the drag history of one device, averaged over the window of the other.
            "mean_of_history_over_window": {
                history: {over: float(drag[history][slice(*steps[over])].mean()) for over in DEVICES}
                for history in DEVICES
            },
            "second_half_mean": {device: float(drag[device][half:].mean()) for device in DEVICES},
            "largest_step_difference_in_second_half": float(np.abs(drag["cuda"] - drag["cpu"])[half:].max()),
            "drag_in_window_smallest_largest": [float(inside.min()), float(inside.max())],
            # Where the windows end at different steps: the drag of the steps only one of them holds, and
            # the lift at the later end, measured from its mean over the second half. Its sign decides
            # whether the last upward crossing has happened yet.
            "drag_of_steps_between_the_ends": drag["cpu"][first:last].tolist(),
            "lift_from_its_mean_at_the_later_end": {
                device: float(lift[device][last] - lift[device][half:].mean()) for device in DEVICES
            } if last < len(lift["cpu"]) else None,
        }), flush=True)
