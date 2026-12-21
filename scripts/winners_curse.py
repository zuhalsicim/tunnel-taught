# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""How much of a winning score is the grid? An optimiser searches for the lowest drag on a coarse judge;
the winners after 64, 128, ... tries are then scored again by a finer judge at four grid positions.

  python scripts/winners_curse.py search  > results/winners_curse_search.jsonl
  python scripts/winners_curse.py rescore < results/winners_curse_search.jsonl > results/winners_curse.json
  python scripts/winners_curse.py table   < results/winners_curse.json

The search needs the optimiser of the dependency group "study": uv run --group study python ...
The last command prints the table of entry 10 of DECISIONS.md and the rank correlation quoted under it.
"""
import json
import sys
from pathlib import Path

import cma
import numpy as np
import warp as wp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tunnel_taught import shapes  # noqa: E402
from tunnel_taught.tunnel import Task, simulate  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
TASK = Task()
COARSE = {"n": 12, "walls": "staircase"}  # the judge of the first trial
FINE = {"n": 24, "walls": "curved"}
OFFSETS = [(0.0, 0.0), (0.5, 0.5), (0.25, 0.75), (0.75, 0.25)]
POPULATION, GENERATIONS = 64, 32
PENALTY = 10.0  # drag given to a shape the judge refuses
CONTROLS = 48  # shapes drawn from all tries without looking at their score


def drags(params: list, offset: tuple[float, float] = (0.0, 0.0), **judge) -> list[float]:
    outlines = [shapes.outline(np.asarray(p), TASK.y_max) for p in params]
    return [r["drag"] if r["ok"] else PENALTY for r in simulate(TASK, outlines, offset=offset, **judge)]


def search() -> None:
    low, high = shapes.bounds(TASK.x_min, TASK.x_max)
    options = {"bounds": [low.tolist(), high.tolist()], "CMA_stds": (high - low).tolist(),
               "popsize": POPULATION, "seed": 1, "verbose": -9}
    strategy = cma.CMAEvolutionStrategy((0.5 * (low + high)).tolist(), 0.25, options)
    for generation in range(GENERATIONS):
        candidates = [c.tolist() for c in strategy.ask()]
        scores = drags(candidates, **COARSE)
        strategy.tell(candidates, scores)
        print(json.dumps({"generation": generation, "params": candidates, "drag": scores}), flush=True)


def read_tries(lines) -> list[tuple[float, list[float]]]:
    """All tries of the search in the order they were made, as (coarse drag, parameters)."""
    tries = []
    for line in lines:
        generation = json.loads(line)
        tries += zip(generation["drag"], generation["params"], strict=True)
    return tries


def judged(group: list[tuple[float, list[float]]]) -> list[dict]:
    """Score the shapes again: by the fine judge and by the coarse one, each at four grid positions."""
    params = [p for _, p in group]
    fine = np.array([drags(params, offset, **FINE) for offset in OFFSETS])
    coarse = np.array([drags(params, offset, **COARSE) for offset in OFFSETS])
    rows = []
    for k, (drag, p) in enumerate(group):
        truth = float(fine[:, k].mean())
        rows.append({"coarse": drag, "coarse_by_position": coarse[:, k].tolist(),
                     "fine_by_position": fine[:, k].tolist(), "fine_mean": truth,
                     # How much worse the shape really is than the score it won with.
                     "inflation_percent": round(100.0 * (truth / drag - 1.0), 2), "params": p})
    return rows


def rescore() -> None:
    tries = read_tries(sys.stdin)
    counts = [POPULATION * 2**k for k in range(16) if POPULATION * 2**k <= len(tries)]
    winners = judged([min(tries[:count]) for count in counts])
    rng = np.random.default_rng(1)
    controls = judged([tries[i] for i in rng.choice(len(tries), size=min(CONTROLS, len(tries)), replace=False)])
    inflation = [row["inflation_percent"] for row in controls]
    print(json.dumps({
        "coarse": COARSE, "fine": FINE, "offsets": OFFSETS, "tries": len(tries),
        "winners": dict(zip(map(str, counts), winners, strict=True)),
        "controls": controls,
        "controls_inflation_percent": {"mean": round(float(np.mean(inflation)), 2),
                                       "std": round(float(np.std(inflation)), 2)},
    }, indent=1))


def table() -> None:
    report = json.load(sys.stdin)
    print("| Tries | Best practice drag | Its official drag | Spread | Official against practice | "
          "Practice drag at the four positions |")
    print("|---|---|---|---|---|---|")
    for count, row in report["winners"].items():
        fine, coarse = row["fine_by_position"], row["coarse_by_position"]
        print(f"| {int(count):,} | {row['coarse']:.3f} | {row['fine_mean']:.3f} | {max(fine) - min(fine):.3f} | "
              f"{row['inflation_percent']:+.1f} % | {min(coarse):.3f} to {max(coarse):.3f} |")
    controls, blind = report["controls"], report["controls_inflation_percent"]
    practice, official = ([row[key] for row in controls] for key in ("coarse", "fine_mean"))
    print(f"| {len(controls)} drawn blind | | {min(official):.3f} to {max(official):.3f} | | "
          f"{blind['mean']:+.1f} % on average, standard deviation {blind['std']:.1f} | |")
    # The two judges put the blind sample in the same order where this is 1.
    ranks = [np.argsort(np.argsort(drags)) for drags in (practice, official)]
    print()
    print("Rank correlation between practice and official drag over the blind sample: "
          f"{float(np.corrcoef(*ranks)[0, 1]):.3f}")


if __name__ == "__main__":
    {"search": search, "rescore": rescore, "table": table}[sys.argv[1]]()
