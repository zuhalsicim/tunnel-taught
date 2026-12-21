# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Official scoring, blockage-height sweeps, and JSON summary aggregation for drag-floor runs."""

from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
for extra in (str(SCRIPTS_DIR), str(ROOT / "src")):
    if extra not in sys.path:
        sys.path.insert(0, extra)

from drag_floor_adjoint import NOSE, TAIL, TASK, best_known  # noqa: E402

from tunnel_taught import judge, tunnel  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402


def board() -> dict[str, list[list[float]] | None]:
    """The outlines the floor is held against: the bare cargo, the long search's winner and the best
    attempts of the taught model and of Claude Fable."""
    out: dict[str, list[list[float]] | None] = {"bare cargo": None, "long search, 2,048 tries": best_known()}
    for name in ("lfm3-1.7b-grpo", "claude-fable"):
        text = (ROOT / f"results/exam/{name}.jsonl").read_text(encoding="utf-8")
        rows = [json.loads(line) for line in text.splitlines()]
        out[name] = min((r for r in rows if r.get("ok") and r.get("drag")), key=lambda r: r["drag"])["points"]
    return out


def ends(files: list[str], last: int) -> dict[str, list[list[float]]]:
    """The start and the last `last` steps of every descent."""
    parsed = []
    for name in files:
        rows = [json.loads(line) for line in Path(name).read_text(encoding="utf-8").splitlines() if line.strip()]
        if rows:
            parsed.append((name, rows))
    starts = [rows[0]["start"] for _, rows in parsed]
    out = {}
    for idx, (name, rows) in enumerate(parsed):
        start = rows[0]["start"]
        label = f"{start} [{Path(name).stem}]" if starts.count(start) > 1 else start
        if f"{label}: start" in out:
            label = f"{label}#{idx}"
        out[f"{label}: start"] = rows[0]["points"]
        for row in rows[-last:]:
            out[f"{label}: step {row['step']}"] = row["points"]
    return out


def _reference_summary(results: list[dict]) -> dict:
    """Mean drag across positions when every position was stable, otherwise the failed results."""
    if all(r.get("ok") and "drag" in r for r in results):
        drags = [r["drag"] for r in results]
        return {"ok": True, "drag": sum(drags) / len(drags), "drag_by_position": drags}
    return {"ok": False, "results": results}


def score(files: list[str]) -> None:
    """The official judge and the 48-cell reference (curved walls, the first two positions, as in entry 8)
    for the board's outlines and the ends of the descents."""
    shapes_ = {**board(), **ends(files, 5)}
    names, outlines = list(shapes_), list(shapes_.values())
    official = judge.official(TASK, outlines)
    reference = [tunnel.simulate(TASK, outlines, 48, "curved", None, offset) for offset in judge.POSITIONS[:2]]
    for k, name in enumerate(names):
        ref_summary = _reference_summary([runs[k] for runs in reference])
        print(
            json.dumps(
                {"shape": name, "points": outlines[k], "official": official[k], "reference_48": ref_summary}
            ),
            flush=True,
        )


def heights(files: list[str]) -> None:
    """Blockage: the bare cargo, the long search's winner and the descents' last outlines in tunnels 10, 20
    and 40 diameters tall, at the official grid and its first two positions."""
    shapes_ = {"bare cargo": None, "long search, 2,048 tries": best_known(), **ends(files, 1)}
    shapes_ = {name: points for name, points in shapes_.items() if not name.endswith(": start")}
    for height in (10.0, 20.0, 40.0):
        task = Task(height=height)
        runs = [
            tunnel.simulate(task, list(shapes_.values()), judge.OFFICIAL_CELLS, "curved", None, offset)
            for offset in judge.POSITIONS[:2]
        ]
        for k, name in enumerate(shapes_):
            summary_row = _reference_summary([run[k] for run in runs])
            print(json.dumps({"height": height, "shape": name, **summary_row}), flush=True)


def corner(points: list[list[float]], vertex: int) -> float:
    """The angle of the outline at one vertex, in degrees, between the edges to its two neighbours."""
    x, y = points[vertex]
    (xa, ya), (xb, yb) = points[vertex - 1], points[(vertex + 1) % len(points)]
    u, v = np.array([xa - x, ya - y]), np.array([xb - x, yb - y])
    return math.degrees(math.acos(float(u @ v / np.linalg.norm(u) / np.linalg.norm(v))))


def summary(folder: str) -> None:
    """Every figure the README and the paper quote, from the files of one run (results/drag_floor/), and
    from the CMA-ES search under the official judge when the folder holds it (cma/verified.json)."""
    here = Path(folder)

    def rows(name: str) -> list[dict]:
        return [json.loads(line) for line in (here / name).read_text(encoding="utf-8").splitlines() if line.strip()]

    checks = [r for r in rows("check.jsonl") if "adjoint" in r]
    out: dict = {
        "check": {
            "compared": len(checks),
            "largest_relative_difference": max(
                abs(r["adjoint"] - r["finite_difference"]) / abs(r["finite_difference"]) for r in checks
            ),
        }
    }
    out["memory"] = {str(r["memory"]): r["cosine_to_longest"] for r in rows("memory.jsonl")}
    scored = {r["shape"]: r for r in rows("score.jsonl")}
    out["board"] = {
        name: {
            "official": scored[name]["official"]["drag"],
            "official_spread": scored[name]["official"]["spread"],
            "reference_48": scored[name]["reference_48"]["drag"],
        }
        for name in ("bare cargo", "long search, 2,048 tries", "lfm3-1.7b-grpo", "claude-fable")
    }
    out["descents"] = {}
    for start in ("best", "bare"):
        steps = rows(f"descent_{start}.jsonl")
        moves = [
            (float(np.dot(x["gradient"], np.subtract(y["theta"], x["theta"]))), y["drag"] - x["drag"])
            for x, y in itertools.pairwise(steps)
        ]
        late = moves[-20:]
        ends_ = [scored[f"{start}: step {r['step']}"] for r in steps[-5:]]
        official = [e["official"]["drag"] for e in ends_]
        out["descents"][start] = {
            "steps": steps[-1]["step"],
            "minutes": steps[-1]["seconds"] / 60,
            "window_drag_first": steps[0]["drag"],
            "window_drag_lowest": min(r["drag"] for r in steps),
            "window_drag_last": steps[-1]["drag"],
            "official_start": scored[f"{start}: start"]["official"]["drag"],
            "official_last_five_mean": float(np.mean(official)),
            "official_last_five_lowest": min(official),
            "official_last_five_highest": max(official),
            "reference_48_last_five_mean": float(np.mean([e["reference_48"]["drag"] for e in ends_])),
            "sign_agreement": sum((p < 0) == (a < 0) for p, a in moves),
            "moves": len(moves),
            "first_five_predicted": [p for p, _ in moves[:5]],
            "first_five_measured": [a for _, a in moves[:5]],
            "late_sign_agreement": sum((p < 0) == (a < 0) for p, a in late),
            "late_moves": len(late),
            "late_median_predicted": float(np.median([abs(p) for p, _ in late])),
            "late_median_measured": float(np.median([abs(a) for _, a in late])),
            "corners": {
                when: {
                    "nose": corner(r["points"], NOSE),
                    "tail": corner(r["points"], TAIL),
                    "length": r["theta"][1] - r["theta"][0],
                }
                for when, r in (("start", steps[0]), ("end", steps[-1]))
            },
        }
    tall = rows("heights.jsonl")
    out["heights"] = {f"{r['height']:g}": {} for r in tall}
    for r in tall:
        bare_ = next(t["drag"] for t in tall if t["height"] == r["height"] and t["shape"] == "bare cargo")
        out["heights"][f"{r['height']:g}"][r["shape"]] = {"drag": r["drag"], "to_bare": r["drag"] / bare_}
    best = out["board"]["long search, 2,048 tries"]
    found = {"descent": min(d["official_last_five_lowest"] for d in out["descents"].values())}
    if (here / "cma/verified.json").exists():
        searched = json.loads((here / "cma/verified.json").read_text(encoding="utf-8"))
        cma = [r for r in searched if r["name"].startswith("cma-")]
        scored_ = [r for r in cma if r["official"].get("ok") and "drag" in r["official"]]
        out["cma"] = {"candidates": len(cma), "scored": len(scored_)}
        if scored_:
            lowest = min(scored_, key=lambda r: r["official"]["drag"])
            out["cma"] |= {
                "lowest": lowest["name"],
                "official": lowest["official"]["drag"],
                "official_spread": lowest["official"]["spread"],
                "reference_48": lowest["reference_48"].get("drag"),
            }
            found["cma"] = lowest["official"]["drag"]
    out["gap"] = {
        "board_best": best["official"],
        "board_best_spread": best["official_spread"],
        "lowest_found": found,
        "board_best_minus_lowest": best["official"] - min(found.values()),
    }
    print(json.dumps(out, indent=1))
