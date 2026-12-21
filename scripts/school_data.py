# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The school's data, made by the tunnel alone. One JSON line per batch of runs.

  python scripts/school_data.py search --first 0 --count 32 > search-0.jsonl
  python scripts/school_data.py search --first 0 --count 32 --no-lone-cargo > fair/search-0.jsonl
  python scripts/school_data.py shapes --part 0 --parts 2 > shapes-0.jsonl
  python scripts/school_data.py official < shapes-0.jsonl > official-0.jsonl

search: an optimiser (CMA-ES) looks for low practice drag on the training tasks of `school.training_tasks`,
never on the task of the exam. Its outlines are what the designer first learns to write. With --no-lone-cargo
no task has the exam's cargo either (entry 32 of DECISIONS.md).

shapes: outlines in the standard tunnel, scored by the practice judge, for the drag guesser to learn from:
shapes of the family drawn at random, free shapes drawn by hand rules, the outlines of a long search and
every outline the designers of the exam gave. Every tenth line is held out from training.

official: held-out outlines of `shapes`, as many of each kind, scored by the official judge as well, so the
guesser can be held against the score that counts and not only against the judge it learned from.
"""
import argparse
import json
import sys
from pathlib import Path

import cma
import numpy as np
import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import geometry, judge, school, shapes  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
POPULATION, GENERATIONS = 16, 16  # 256 practice runs per training task
PENALTY = 10.0  # what the optimiser is told for an outline the judge refuses or cannot run
HELD_OUT = 10  # every tenth outline of `shapes`


def search(first: int, count: int, device: str | None, lone_cargo: bool = True) -> None:
    drawn = school.training_tasks(first + count, lone_cargo=lone_cargo)
    for number, task in enumerate(drawn[first:], start=first):
        bare = judge.practice(task, [None], device)[0]
        print(json.dumps({"task": number, "bare": bare}), flush=True)
        low, high = shapes.bounds(task.x_min, task.x_max)
        options = {"bounds": [low.tolist(), high.tolist()], "CMA_stds": (high - low).tolist(),
                   "popsize": POPULATION, "seed": 1 + number, "verbose": -9}
        strategy = cma.CMAEvolutionStrategy((0.5 * (low + high)).tolist(), 0.25, options)
        for generation in range(GENERATIONS):
            params = [p.tolist() for p in strategy.ask()]
            outlines = [school.outline(p, task) for p in params]
            results = judge.practice(task, outlines, device)
            strategy.tell(params, [r["drag"] if r["ok"] else refused(task, o) for r, o in zip(results, outlines,
                                                                                             strict=True)])
            print(json.dumps({"task": number, "generation": generation, "params": params, "points": outlines,
                              "drag": [r["drag"] if r["ok"] else None for r in results],
                              "error": [None if r["ok"] else r["error"] for r in results]}), flush=True)


def refused(task: Task, points: list) -> float:
    """What the optimiser is told for an outline that brought no drag back. Beyond a limit of length or area it
    is also told by how much, or a task with a tight limit would give it nothing to go by."""
    over = 0.0
    if task.max_length is not None:
        over += max(0.0, geometry.body_length(task, points) / task.max_length - 1.0)
    if task.max_area is not None:
        over += max(0.0, geometry.body_area(task, points) / task.max_area - 1.0)
    return PENALTY + over


def freehand(rng: np.random.Generator, task: Task) -> list[list[float]]:
    """A closed outline as a person might draw it: a wobbly loop, stretched, somewhere in the build box."""
    vertices = int(rng.integers(5, task.max_vertices + 1))
    angles = np.sort(rng.uniform(0.0, 2.0 * np.pi, vertices))
    radius = np.ones(vertices)
    for k in range(1, 5):
        radius += rng.uniform(0.0, 0.3 / k) * np.cos(k * angles + rng.uniform(0.0, 2.0 * np.pi))
    size, stretch = rng.uniform(0.3, 1.6), rng.uniform(0.5, 4.0)
    cx, cy = rng.uniform(-1.0, 3.0), rng.uniform(-0.6, 0.6)
    xs = np.clip(cx + size * stretch * radius * np.cos(angles), task.x_min, task.x_max)
    ys = np.clip(cy + size * radius * np.sin(angles), -task.y_max, task.y_max)
    return [[round(float(x), 3), round(float(y), 3)] for x, y in zip(xs, ys, strict=True)]


def exam_outlines() -> list[list[list[float]]]:
    """Every outline a designer of the exam had run, once each."""
    seen, found = set(), []
    for file in sorted((ROOT / "results" / "exam").glob("*.jsonl")):
        for line in file.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            for turn in record.get("turns", []) + record.get("unfinished", []):
                if turn.get("points") and turn.get("result") and turn["result"].get("ok"):
                    key = json.dumps(turn["points"])
                    if key not in seen:
                        seen.add(key)
                        found.append(turn["points"])
    return found


def search_outlines(rng: np.random.Generator, count: int) -> list[list[list[float]]]:
    """Outlines tried by the long search of entry 10, which crowd where the drag is low."""
    tries = []
    for line in (ROOT / "results" / "winners_curse_search.jsonl").read_text(encoding="utf-8").splitlines():
        tries += json.loads(line)["params"]
    picked = rng.choice(len(tries), size=min(count, len(tries)), replace=False)
    return [shapes.outline(np.asarray(tries[i]), Task().y_max) for i in sorted(picked)]


def candidates(rng: np.random.Generator, family: int, drawn: int, searched: int) -> list[tuple[str, list]]:
    task = Task()
    low, high = shapes.bounds(task.x_min, task.x_max)
    out = [("family", shapes.outline(rng.uniform(low, high), task.y_max, int(rng.choice([16, 24, 32, 64]))))
           for _ in range(family)]
    out += [("freehand", freehand(rng, task)) for _ in range(drawn)]
    out += [("search", points) for points in search_outlines(rng, searched)]
    out += [("exam", points) for points in exam_outlines()]
    return out


def shapes_part(part: int, parts: int, device: str | None, batch: int = 16) -> None:
    every = candidates(np.random.default_rng(2), family=3000, drawn=3000, searched=800)
    mine = [(index, kind, points) for index, (kind, points) in enumerate(every) if index % parts == part]
    for start in range(0, len(mine), batch):
        group = mine[start:start + batch]
        results = judge.practice(Task(), [points for _, _, points in group], device)
        for (index, kind, points), result in zip(group, results, strict=True):
            print(json.dumps({"index": index, "kind": kind, "held_out": index % HELD_OUT == 0, "points": points,
                              "drag": result["drag"] if result["ok"] else None,
                              "error": None if result["ok"] else result["error"]}), flush=True)


def official(device: str | None, limit: int, batch: int = 16) -> None:
    lines = [json.loads(line) for line in sys.stdin if line.strip()]
    ran = [line for line in lines if line["held_out"] and line["drag"] is not None]
    # The same number of each kind, so the guesser is held against free shapes and the exam's as well.
    kinds = sorted({line["kind"] for line in ran})
    kept = [line for kind in kinds for line in [line for line in ran if line["kind"] == kind][:limit // len(kinds)]]
    for start in range(0, len(kept), batch):
        group = kept[start:start + batch]
        for line, result in zip(group, judge.official(Task(), [line["points"] for line in group], device),
                                strict=True):
            print(json.dumps({"index": line["index"], "kind": line["kind"], "practice": line["drag"],
                              "official": result["drag"] if result["ok"] else None,
                              "spread": result.get("spread"), "error": result.get("error")}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=["search", "shapes", "official"])
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=64)
    parser.add_argument("--part", type=int, default=0)
    parser.add_argument("--parts", type=int, default=1)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--device", default=None)
    parser.add_argument("--no-lone-cargo", dest="lone_cargo", action="store_false",
                        help="search: leave out every task with the exam's cargo")
    args = parser.parse_args()
    if args.what == "search":
        search(args.first, args.count, args.device, args.lone_cargo)
    elif args.what == "shapes":
        shapes_part(args.part, args.parts, args.device)
    else:
        official(args.device, args.limit)
