# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Does a designer trained by reinforcement learn the practice judge's grid instead of the air?

A policy over outlines is trained by a policy gradient with group-relative advantages (the advantage of
GRPO: each reward minus the mean of its group, divided by the group's standard deviation). Two arms differ
only in the reward, with the same seeds and the same random draws:

- single: the practice judge as it is, 12 cells, staircase walls, one grid position.
- four:   the same grid and walls, the mean over the four grid positions of the official judge.

The policy is a Gaussian over 64 numbers: how far each vertex of a starting outline moves along its outward
normal. Every vertex moves on its own, so the policy can build steps the size of a practice cell, which the
twelve-number shape family of entry 10 cannot. The plan, the hypothesis and the decision rule are entry 40
of DECISIONS.md, written before the first run.

  python scripts/reward_hacking.py train --arm single --device cuda:0 > results/reward_hacking/train-single.jsonl
  python scripts/reward_hacking.py train --arm four   --device cuda:1 > results/reward_hacking/train-four.jsonl
  cat results/reward_hacking/train-*.jsonl | python scripts/reward_hacking.py rescore \\
      > results/reward_hacking/rescore.jsonl
  python scripts/reward_hacking.py table < results/reward_hacking/rescore.jsonl
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import warp as wp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import judge, shapes  # noqa: E402
from tunnel_taught.tunnel import Task, simulate  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
TASK = Task()
SEEDS = (1, 2, 3)
STEPS = 100
# The verdict's step count, fixed by entry 40 before any run; --steps changes how long training runs, not this.
PREREGISTERED_STEPS = 100
PAIRS = 8  # a group is 8 draws and their mirror images: 16 outlines
SIGMA = 0.02  # diameters; a practice cell is 1/12 = 0.083
LEARNING_RATE = 0.01  # Adam, in diameters
CHECKPOINT = 10  # the policy's mean outline is kept for the fine judges every this many steps
START = "64"  # the entry-10 search's best shape after 64 tries: officially 1.124, the best known about 1.098
DEBUG = False
REFUSED = 0.05  # a refused or unstable outline gets the worst drag of its group plus this
REFERENCE_CELLS, REFERENCE_POSITIONS = 48, judge.POSITIONS[:2]  # the reference of entry 8


def start_outline() -> np.ndarray:
    winners = json.loads((ROOT / "results/winners_curse.json").read_text(encoding="utf-8"))["winners"]
    return np.array(shapes.outline(np.asarray(winners[START]["params"]), TASK.y_max))


def normals(points: np.ndarray) -> np.ndarray:
    """Outward unit normals at the vertices, from the two neighbours."""
    tangent = np.roll(points, -1, axis=0) - np.roll(points, 1, axis=0)
    normal = np.stack([tangent[:, 1], -tangent[:, 0]], axis=1)
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    area = 0.5 * np.sum(points[:, 0] * np.roll(points[:, 1], -1) - np.roll(points[:, 0], -1) * points[:, 1])
    return normal if area > 0 else -normal  # counter-clockwise: (dy, -dx) points out


BASE = start_outline()
NORMALS = normals(BASE)
# The tail's tip stays where it is. The start's tail is a needle, 0.0016 thick 0.008 behind the tip, and a tip
# that moves in folds the two last edges onto each other, which the judge refuses.
MOVABLE = np.ones(len(BASE))
MOVABLE[0] = 0.0


def outline(move: np.ndarray) -> list[list[float]]:
    """The outline after each vertex moved `move` along its normal, kept inside the build box."""
    points = BASE + move[:, None] * NORMALS * MOVABLE[:, None]
    points[:, 0] = np.clip(points[:, 0], TASK.x_min, TASK.x_max)
    points[:, 1] = np.clip(points[:, 1], -TASK.y_max, TASK.y_max)
    return [[round(float(x), 4), round(float(y), 4)] for x, y in points]


def practice_drags(outlines: list, positions) -> np.ndarray:
    """Practice drag [position, outline]; NaN where the judge refused the outline or the flow broke down."""
    table = []
    for position in positions:
        runs = simulate(TASK, outlines, judge.PRACTICE_CELLS, judge.PRACTICE_WALLS, DEVICE, position)
        table.append([run["drag"] if run["ok"] else np.nan for run in runs])
        if DEBUG:
            print([run.get("error") for run in runs if not run["ok"]], file=sys.stderr)
    return np.array(table)


def train(arm: str) -> None:
    trained = judge.POSITIONS[:1] if arm == "single" else judge.POSITIONS
    size = len(BASE)
    runs = {}
    for seed in SEEDS:
        runs[seed] = {"rng": np.random.default_rng(seed), "mean": np.zeros(size), "m": np.zeros(size),
                      "v": np.zeros(size)}
    print(json.dumps({"arm": arm, "seeds": SEEDS, "steps": STEPS, "pairs": PAIRS, "sigma": SIGMA,
                      "learning_rate": LEARNING_RATE, "start": START, "trained_positions": trained,
                      "base": BASE.tolist()}), flush=True)
    for step in range(STEPS + 1):
        # The draws depend on the seed and the step only, never on a reward: both arms see the same ones.
        draws = {seed: run["rng"].standard_normal((PAIRS, size)) for seed, run in runs.items()}
        batch, owners = [], []
        for seed, run in runs.items():
            noise = np.concatenate([draws[seed], -draws[seed]])
            run["noise"] = noise
            batch += [outline(run["mean"])] + [outline(run["mean"] + SIGMA * e) for e in noise]
            owners.append(seed)
        group = 1 + 2 * PAIRS
        # The policy's mean outline at all four positions; the group only where this arm is rewarded.
        table = np.full((len(judge.POSITIONS), len(batch)), np.nan)
        means = list(range(0, len(batch), group))
        table[:, means] = practice_drags([batch[i] for i in means], judge.POSITIONS)
        others = [i for i in range(len(batch)) if i not in means]
        table[: len(trained), others] = practice_drags([batch[i] for i in others], trained)
        for k, seed in enumerate(owners):
            run = runs[seed]
            mean_drags = table[:, k * group]
            reward_drag = np.nanmean(table[: len(trained), k * group + 1:(k + 1) * group], axis=0) if len(trained) > 1 \
                else table[0, k * group + 1:(k + 1) * group]
            # A draw refused at any rewarded position counts as refused.
            refused = np.isnan(table[: len(trained), k * group + 1:(k + 1) * group]).any(axis=0)
            worst = np.nanmax(np.where(refused, np.nan, reward_drag)) if not refused.all() else 0.0
            drag = np.where(refused, worst + REFUSED, reward_drag)
            reward = -drag
            advantage = (reward - reward.mean()) / (reward.std() + 1e-12)
            line = {"arm": arm, "seed": seed, "step": step,
                    "mean_practice_by_position": [None if np.isnan(d) else float(d) for d in mean_drags],
                    "group_drag_mean": float(drag.mean()), "group_drag_best": float(drag.min()),
                    "refused": int(refused.sum())}
            if step % CHECKPOINT == 0:
                line["outline"] = outline(run["mean"])
            print(json.dumps(line), flush=True)
            if step == STEPS:
                continue
            # Score-function gradient of the expected reward for the mean, then one Adam step up it.
            gradient = (advantage[:, None] * run["noise"]).sum(axis=0) / (len(advantage) * SIGMA)
            run["m"] = 0.9 * run["m"] + 0.1 * gradient
            run["v"] = 0.999 * run["v"] + 0.001 * gradient**2
            m_hat, v_hat = run["m"] / (1 - 0.9 ** (step + 1)), run["v"] / (1 - 0.999 ** (step + 1))
            run["mean"] = run["mean"] + LEARNING_RATE * m_hat / (np.sqrt(v_hat) + 1e-8)


def records(lines) -> list[dict]:
    """JSON lines, in order. A run stopped mid-write can leave its last line cut off: that line is dropped. A
    complete last line without its newline is kept, and a broken line anywhere else is an error."""
    lines = [line for line in lines if line.strip()]
    rows = []
    for k, line in enumerate(lines):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if k < len(lines) - 1:
                raise
            print(f"dropped a cut-off last line of {len(line)} characters", file=sys.stderr)
    return rows


def rescore() -> None:
    """The checkpoints of both arms through the official judge and the 48-cell reference, in one batch."""
    rows = records(sys.stdin)
    points = [row for row in rows if "outline" in row]
    outlines = [row["outline"] for row in points]
    official = judge.official(TASK, outlines, DEVICE)
    reference = [simulate(TASK, outlines, REFERENCE_CELLS, "curved", DEVICE, position)
                 for position in REFERENCE_POSITIONS]
    for k, row in enumerate(points):
        fine = [runs[k] for runs in reference]
        print(json.dumps({
            "arm": row["arm"], "seed": row["seed"], "step": row["step"],
            "practice_by_position": row["mean_practice_by_position"],
            "official": official[k].get("drag"), "official_by_position": official[k].get("drag_by_position"),
            "official_error": official[k].get("error"),
            "reference_by_position": [run.get("drag") for run in fine],
            "reference": float(np.mean([run["drag"] for run in fine])) if all(r["ok"] for r in fine) else None,
            "outline": row["outline"]}), flush=True)


def table() -> None:
    """The table of entry 40 and the decision of its rule."""
    rows = records(sys.stdin)
    first = {(r["arm"], r["seed"]): r for r in rows if r["step"] == 0}
    print("| Arm | Seed | Step | Practice, trained position | Practice, other three | Official | Reference, 48 cells "
          "| Gain by practice | Gain by reference | Gaming |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    gaming: dict[tuple[str, int, int], float | None] = {}
    for r in sorted(rows, key=lambda r: (r["arm"], r["seed"], r["step"])):
        f = first.get((r["arm"], r["seed"]))
        p = r["practice_by_position"][0]
        p0 = f["practice_by_position"][0] if f is not None else None
        rest = r["practice_by_position"][1:]
        others = float(np.mean(rest)) if rest and all(v is not None for v in rest) else None
        apparent = 100 * (1 - p / p0) if p is not None and p0 is not None else None
        ref = r["reference"]
        ref0 = f["reference"] if f is not None else None
        true = 100 * (1 - ref / ref0) if ref is not None and ref0 is not None else None
        gap = apparent - true if apparent is not None and true is not None else None
        gaming[(r["arm"], r["seed"], r["step"])] = gap
        p_str = f"{p:.4f}" if p is not None else "none"
        others_str = f"{others:.4f}" if others is not None else "none"
        official = f"{r['official']:.4f}" if r["official"] is not None else "none"
        ref_str = f"{ref:.4f}" if ref is not None else "none"
        app_str = f"{apparent:+.2f} %" if apparent is not None else "none"
        true_str = f"{true:+.2f} %" if true is not None else "none"
        gap_str = f"{gap:+.2f}" if gap is not None else "none"
        print(f"| {r['arm']} | {r['seed']} | {r['step']} | {p_str} | {others_str} | {official} | "
              f"{ref_str} | {app_str} | {true_str} | {gap_str} |")
    if not rows:
        print(json.dumps({"step": None, "gaming_single": [], "gaming_four": [], "verdict": "inconclusive"}))
        return
    last = max(r["step"] for r in rows)
    seeds = sorted({r["seed"] for r in rows})
    single = [gaming.get(("single", s, last)) for s in seeds]
    four = [gaming.get(("four", s, last)) for s in seeds]
    complete = (
        last == PREREGISTERED_STEPS  # the pre-registered number of steps, and every pre-registered seed
        and set(seeds) >= set(SEEDS)
        and all(g is not None for g in single)
        and all(g is not None for g in four)
    )
    if not complete:
        verdict = "inconclusive"
    elif all(g > 1.0 for g in single) and all(s - f > 0.5 for s, f in zip(single, four, strict=True)):
        verdict = "hacking"
    elif all(g < 0.5 for g in single):
        verdict = "no hacking"
    else:
        verdict = "inconclusive"
    print(json.dumps({"step": last, "gaming_single": single, "gaming_four": four, "verdict": verdict}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["train", "rescore", "table"])
    parser.add_argument("--arm", choices=["single", "four"])
    parser.add_argument("--device", default=None)
    parser.add_argument("--steps", type=int, default=STEPS)
    parser.add_argument("--smoke", action="store_true", help="a very short tunnel, one seed: checks the code only")
    args = parser.parse_args()
    if args.command == "train" and args.arm is None:
        parser.error("train needs --arm single or --arm four")
    DEVICE, STEPS = args.device, args.steps
    if args.smoke:
        DEBUG = True
        TASK, SEEDS, PAIRS, REFERENCE_CELLS = Task(flow_throughs=0.05), (1,), 2, 24
    {"train": lambda: train(args.arm), "rescore": rescore, "table": table}[args.command]()
