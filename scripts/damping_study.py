# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""What the damping stretch before the outlet does, and how far a tunnel of 20 can be trusted with a tall
body (DECISIONS.md, entry 16). One JSON line per outline, after one line of counts.

  python scripts/damping_study.py > results/damping_study.jsonl

The first line counts the answers of the first sitting that went through its tunnel, by the height of the
body across the wind (outline and cargo together, in cargo diameters): how many got a drag and how many
runs became unstable.

The outlines are answers of that sitting, each distinct one once: those its practice judge could not
finish ("unstable"), those it gave a drag of 2.5 or more ("high"), every fortieth of the others in the
order of their drag ("sample"), and the bare cargo. Each goes through the practice judge of today in six
tunnels: the tunnel of the task without the damping stretch, with half of it and with all of it, and a
tunnel twice as long without the stretch, with it and with twice the stretch. In the long tunnel the
outlet is 35 diameters behind the cargo and not 15, and a run lasts as long in cargo diameters as in the
short one. A drag of null is a run that became unstable, and "refused" is an outline that the rules of
today turn away before the tunnel.

The file in results/ was measured at commit 742c53b, before the rule that no two edges of an outline may
lie on each other. 25 of its 132 outlines have such edges. They have their drags there, and in a run of
today they read "refused" in every tunnel.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import judge  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
HIGH = 2.5
EVERY = 40
BATCH = 16
HEIGHTS = {"below 2.0": (0.0, 2.0), "2.0 to 2.8": (2.0, 2.8), "above 2.8": (2.8, float("inf"))}
SHORT = Task()
LONG = replace(SHORT, length=2.0 * SHORT.length, flow_throughs=SHORT.flow_throughs / 2.0)
TUNNELS = {
    "20": replace(SHORT, damping_length=0.0),
    "20 half": replace(SHORT, damping_length=SHORT.damping_length / 2.0),
    "20 damped": SHORT,
    "40": replace(LONG, damping_length=0.0),
    "40 damped": LONG,
    "40 damped twice": replace(LONG, damping_length=2.0 * LONG.damping_length),
}


def height(points: list) -> float:
    """How tall the body is across the wind: the outline and the cargo of diameter 1 together."""
    across = [y for _, y in points]
    return max(*across, 0.5) - min(*across, -0.5)


def answers() -> list[dict]:
    """The answers of the first sitting that went through its tunnel, each with what the first judge told
    its designer: a drag, or None for a run that became unstable."""
    found = []
    for file in sorted((ROOT / "results/exam").glob("*.jsonl")):
        for line in map(json.loads, file.read_text(encoding="utf-8").splitlines()):
            if line.get("judge", 1) != 1 or line["task"] != 0:
                continue
            for number, turn in enumerate(line.get("turns", []), 1):
                result = turn["result"]
                if result and (result["ok"] or "unstable" in result["error"]):
                    found.append({"designer": line["designer"], "attempt": line["attempt"], "answer": number,
                                  "told": result.get("drag"), "height": round(height(turn["points"]), 4),
                                  "points": turn["points"]})
    return found


def drags(task: Task, shapes: list) -> list[float | str | None]:
    """What the practice judge says about each shape in one tunnel: a drag, None for a run that became
    unstable, or "refused" for an outline that never reached the tunnel."""
    results = [result for first in range(0, len(shapes), BATCH)
               for result in judge.practice(task, shapes[first:first + BATCH])]
    return [result["drag"] if result["ok"] else None if "unstable" in result["error"] else "refused"
            for result in results]


if __name__ == "__main__":
    through = answers()
    counts = {name: {"ran": sum(low <= entry["height"] < high and entry["told"] is not None for entry in through),
                     "unstable": sum(low <= entry["height"] < high and entry["told"] is None for entry in through)}
              for name, (low, high) in HEIGHTS.items()}
    print(json.dumps({"group": "answers by height", "answers": len(through), **counts}), flush=True)
    distinct = list({json.dumps(entry["points"]): entry for entry in reversed(through)}.values())[::-1]
    ran = sorted((entry for entry in distinct if entry["told"] is not None), key=lambda entry: entry["told"])
    groups = {
        "cargo": [{"points": None}],
        "sample": [entry for entry in ran if entry["told"] < HIGH][::EVERY],
        "high": [entry for entry in ran if entry["told"] >= HIGH],
        "unstable": [entry for entry in distinct if entry["told"] is None],
    }
    for group, entries in groups.items():
        shapes = [entry["points"] for entry in entries]
        measured = {name: drags(task, shapes) for name, task in TUNNELS.items()}
        for k, entry in enumerate(entries):
            head = {name: value for name, value in entry.items() if name != "points"}
            print(json.dumps({"group": group, **head, "drag": {name: measured[name][k] for name in TUNNELS}}),
                  flush=True)
