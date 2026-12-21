# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Official-judge CMA-ES floor search on one Modal A100-40GB card.

Searches two symmetric 64-vertex CST shape families (10 parameters each, wider nose/tail exponents and 6
Bernstein terms, immune to the fixed-mask Bouzidi cell-flip sawtooth) directly on the 24-cell curved judge:
  1. "free": unconstrained polygon (unioned with the cargo circle, as the official judge allows)
  2. "wrapped": polygon that strictly encloses the whole cargo circle (directly importable into the web app)

Both arms evaluate together as one 32-shape GPU batch per generation, then the top candidates from each arm
plus bare cargo and the 2,048-try winner are verified on:
  - Full 4-position official judge (24 cells, curved)
  - 48-cell curved reference (2 positions)
  - Practice judge (12 cells, staircase)
"""
import argparse
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import modal

image = modal.Image.debian_slim(python_version="3.13").apt_install("git").pip_install("uv")
APP = "tunnel-taught-cma-floor"
app = modal.App(APP, image=image)
HOURS = 0.55
SEARCH_MINUTES = 22.0
GPU = "A100-40GB"

WORKER_SCRIPT = r'''
import json
import math
import sys
import time
from math import comb
from pathlib import Path

import cma
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import geometry, judge, shapes, tunnel
from tunnel_taught.tasks import Task

TASK = Task()
SERIES = 6
LOW = np.array([-3.0, 0.55, 0.2, 0.25] + [0.01] * SERIES, dtype=float)
HIGH = np.array([-0.55, 8.5, 3.0, 4.0] + [1.8] * SERIES, dtype=float)
MIN_HALF = 0.008
WRAP_R = 0.506


def to_phys(u: np.ndarray) -> np.ndarray:
    return LOW + np.clip(u, 0.0, 1.0) * (HIGH - LOW)


def to_unit(p: np.ndarray) -> np.ndarray:
    return np.clip((p - LOW) / (HIGH - LOW), 0.0, 1.0)


def build_outline(u: np.ndarray, wrapped: bool, vertices: int = 64) -> list[list[float]]:
    p = to_phys(u)
    nose, tail, n1, n2 = p[:4]
    coeffs = p[4:]
    chord = tail - nose
    top = vertices // 2 + 1
    psi_up = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, top)))
    psi_low = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, vertices - top + 2)))[1:-1]

    def half_y(psi: np.ndarray, xs: np.ndarray) -> np.ndarray:
        poly = sum(
            coeffs[k] * comb(SERIES - 1, k) * (psi ** k) * ((1.0 - psi) ** (SERIES - 1 - k))
            for k in range(SERIES)
        )
        y = chord * (psi ** n1) * ((1.0 - psi) ** n2) * poly
        interior = (psi > 0.0) & (psi < 1.0)
        y = np.where(interior, np.maximum(y, MIN_HALF), 0.0)
        if wrapped:
            # Smoothly ensure the fairing strictly wraps the cargo circle r = 0.5 at every x.
            cargo_y = np.sqrt(np.maximum(0.0, WRAP_R * WRAP_R - xs * xs))
            y = np.where(interior, np.maximum(y, cargo_y), 0.0)
        return np.minimum(y, TASK.y_max)

    xs_up = nose + chord * psi_up
    xs_low = nose + chord * psi_low
    ys_up = half_y(psi_up, xs_up)
    ys_low = -half_y(psi_low, xs_low)
    xs = np.concatenate([xs_up, xs_low])
    ys = np.concatenate([ys_up, ys_low])
    return [[round(float(x), 4), round(float(y), 4)] for x, y in zip(xs, ys, strict=True)]


def best_known_outline() -> list[list[float]]:
    winners = json.loads((ROOT / "results/winners_curse.json").read_text(encoding="utf-8"))["winners"]
    return shapes.outline(np.array(winners["2048"]["params"]), TASK.y_max)


def eval_two_pos(outlines: list[list[list[float]]]) -> list[float]:
    r0 = tunnel.simulate(TASK, outlines, judge.OFFICIAL_CELLS, judge.OFFICIAL_WALLS, "cuda:0", judge.POSITIONS[0])
    r1 = tunnel.simulate(TASK, outlines, judge.OFFICIAL_CELLS, judge.OFFICIAL_WALLS, "cuda:0", judge.POSITIONS[1])
    costs = []
    for a, b in zip(r0, r1, strict=True):
        if a.get("ok") and b.get("ok"):
            costs.append(0.5 * (a["drag"] + b["drag"]))
        else:
            costs.append(5.0)
    return costs


def main() -> None:
    out_dir = Path(sys.argv[1])
    search_minutes = float(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "cma_trace.jsonl"

    # Seed "free" near the symmetric projection of the 2,048-try winner (nose=-1.62, tail=2.91, n1=1.13, n2=1.46).
    x0_free = to_unit(np.array([-1.62, 2.91, 1.15, 1.48, 0.72, 0.62, 0.45, 0.30, 0.25, 0.35]))
    # Seed "wrapped" near a sleek cargo-wrapping fairing.
    x0_wrap = to_unit(np.array([-1.70, 3.40, 0.75, 1.30, 0.55, 0.42, 0.32, 0.26, 0.22, 0.20]))

    opts = {"bounds": [0.0, 1.0], "popsize": 16, "verbose": -9}
    es_free = cma.CMAEvolutionStrategy(x0_free.tolist(), 0.20, {**opts, "seed": 2026})
    es_wrap = cma.CMAEvolutionStrategy(x0_wrap.tolist(), 0.20, {**opts, "seed": 2027})

    best_free: list[tuple[float, list[float], list[list[float]]]] = []
    best_wrap: list[tuple[float, list[float], list[list[float]]]] = []
    t0 = time.time()
    max_gens = 40

    with log_path.open("w", encoding="utf-8") as log:
        for gen in range(max_gens):
            if (time.time() - t0) / 60.0 >= search_minutes:
                break
            sols_f = es_free.ask()
            sols_w = es_wrap.ask()
            outlines_f = [build_outline(np.array(s), False) for s in sols_f]
            outlines_w = [build_outline(np.array(s), True) for s in sols_w]

            costs = eval_two_pos(outlines_f + outlines_w)
            cf, cw = costs[: len(sols_f)], costs[len(sols_f) :]

            es_free.tell(sols_f, cf)
            es_wrap.tell(sols_w, cw)

            for c, s, o in zip(cf, sols_f, outlines_f, strict=True):
                if c < 4.0:
                    best_free.append((c, [float(v) for v in s], o))
            for c, s, o in zip(cw, sols_w, outlines_w, strict=True):
                if c < 4.0:
                    best_wrap.append((c, [float(v) for v in s], o))
            best_free.sort(key=lambda item: item[0])
            best_wrap.sort(key=lambda item: item[0])
            best_free = best_free[:20]
            best_wrap = best_wrap[:20]

            row = {
                "gen": gen,
                "elapsed_s": round(time.time() - t0, 1),
                "free_gen_min": round(min(cf), 5),
                "free_best": round(best_free[0][0], 5) if best_free else None,
                "wrap_gen_min": round(min(cw), 5),
                "wrap_best": round(best_wrap[0][0], 5) if best_wrap else None,
                "free_sigma": round(float(es_free.sigma), 4),
                "wrap_sigma": round(float(es_wrap.sigma), 4),
            }
            log.write(json.dumps(row) + "\n")
            log.flush()
            print(json.dumps(row), flush=True)

    # Pick distinct top candidates from each arm for full official 4-position + 48-cell + practice verification.
    def pick_distinct(pool, k=5, min_dist=0.04):
        picked = []
        for item in pool:
            u = np.array(item[1])
            if all(np.linalg.norm(u - np.array(prev[1])) >= min_dist for prev in picked):
                picked.append(item)
                if len(picked) >= k:
                    break
        return picked

    top_f = pick_distinct(best_free, 5)
    top_w = pick_distinct(best_wrap, 5)

    named: list[tuple[str, list[list[float]] | None, list[float] | None]] = [
        ("bare cargo", None, None),
        ("long search, 2,048 tries", best_known_outline(), None),
    ]
    for i, (c, u, o) in enumerate(top_f):
        named.append((f"cma-free-{i + 1}", o, to_phys(np.array(u)).tolist()))
    for i, (c, u, o) in enumerate(top_w):
        named.append((f"cma-wrapped-{i + 1}", o, to_phys(np.array(u)).tolist()))

    outlines_all = [item[1] for item in named]
    print(f"Verifying {len(outlines_all)} shapes on official 24-cell, 48-cell, and practice judges...", flush=True)
    off = judge.official(TASK, outlines_all, "cuda:0")
    prac = judge.practice(TASK, outlines_all, "cuda:0")
    ref0 = tunnel.simulate(TASK, outlines_all, 48, "curved", "cuda:0", judge.POSITIONS[0])
    ref1 = tunnel.simulate(TASK, outlines_all, 48, "curved", "cuda:0", judge.POSITIONS[1])

    summary = []
    for k, (name, pts, phys) in enumerate(named):
        r48 = (
            {"ok": True, "drag": 0.5 * (ref0[k]["drag"] + ref1[k]["drag"]),
             "drag_by_position": [ref0[k]["drag"], ref1[k]["drag"]]}
            if ref0[k].get("ok") and ref1[k].get("ok")
            else {"ok": False}
        )
        summary.append({
            "name": name,
            "official": off[k],
            "reference_48": r48,
            "practice": prac[k],
            "params": phys,
            "points": pts,
        })
    (out_dir / "verified.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("Verification complete.", flush=True)


if __name__ == "__main__":
    main()
'''


@app.function(gpu=GPU, timeout=int(HOURS * 3600) + 600, cpu=4, memory=16384)
def run(revision: str) -> bytes:
    with tempfile.TemporaryDirectory(prefix="cma-floor-") as folder:
        work = Path(folder)
        repo, out = work / "tunnel-taught", work / "out"
        out.mkdir()
        subprocess.run(
            ["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(repo)],
            check=True,
        )
        subprocess.run(["git", "checkout", "--quiet", revision], cwd=repo, check=True)
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
        ).stdout.strip()
        subprocess.run(["uv", "sync", "--quiet", "--locked", "--no-dev", "--group", "study"], cwd=repo, check=True)
        (out / "revision.txt").write_text(f"{revision}\n{commit}\n{GPU}\n", encoding="utf-8")

        worker = repo / "scripts" / "_cma_floor_worker.py"
        worker.write_text(WORKER_SCRIPT, encoding="utf-8")
        proc = subprocess.run(
            ["uv", "run", "--quiet", "--locked", "--no-dev", "--group", "study",
             "python", str(worker), str(out), str(SEARCH_MINUTES)],
            cwd=repo,
            check=False,
        )
        (out / "exit.txt").write_text(f"{proc.returncode}\n", encoding="utf-8")
        tgz = work / "cma_floor.tgz"
        with tarfile.open(tgz, "w:gz") as tar:
            for f in sorted(out.iterdir()):
                tar.add(f, arcname=f.name)
        return tgz.read_bytes()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start")
    start.add_argument("revision")
    start.add_argument("--record", type=Path, required=True)
    fetch = commands.add_parser("fetch")
    fetch.add_argument("call")
    fetch.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.command == "start":
        call = modal.Function.from_name(APP, "run").spawn(args.revision)
        args.record.write_text(call.object_id + "\n", encoding="utf-8")
        print(call.object_id)
    else:
        args.out.write_bytes(modal.FunctionCall.from_id(args.call).get())
        print(f"{args.out}: {args.out.stat().st_size} bytes", file=sys.stderr)


if __name__ == "__main__":
    main()
