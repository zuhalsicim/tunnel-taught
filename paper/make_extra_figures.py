# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Generate the additional figures for the Tunnel-Taught paper from results/.

  uv run --with matplotlib --with pillow python paper/make_extra_figures.py

Writes:
  paper/fig_wake.png           Real CFD vorticity fields: bare cargo vs. 1.7B GRPO fairing
  paper/fig_judge_audit.pdf    Practice vs. official calibration & Judge v2 offset-spread audit
  paper/fig_outlines.pdf       Real 2D polygon outlines drawn by 8 representative designers
  paper/fig_pareto.pdf         Official median drag vs. time per attempt (Pareto frontier)
  paper/fig_rh_and_floor.pdf   Pre-registered reward-hacking curves & autodiff noise wall
  paper/fig_their_shapes.png   Real CFD vorticity renders of canonical bodies (Ahmed, NACA, Tower)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Polygon  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
PAPER = ROOT / "paper"

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.0,
    "axes.titlesize": 8.5,
    "axes.labelsize": 8.0,
    "xtick.labelsize": 7.2,
    "ytick.labelsize": 7.2,
    "legend.fontsize": 6.8,
})


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def trim_whitespace(img: Image.Image, pad: int = 12) -> Image.Image:
    rgb = img.convert("RGB")
    bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = Image.eval(rgb, lambda x: x)
    # Find bounding box of non-near-white pixels
    px = rgb.load()
    w, h = rgb.size
    left, top, right, bottom = w, h, 0, 0
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            if r < 248 or g < 248 or b < 248:
                if x < left:
                    left = x
                if x > right:
                    right = x
                if y < top:
                    top = y
                if y > bottom:
                    bottom = y
    left = max(0, left - pad)
    top = max(0, top - pad)
    right = min(w, right + pad)
    bottom = min(h, bottom + pad)
    _ = bg, diff
    return rgb.crop((left, top, right, bottom))


def make_fig_wake() -> None:
    src = Image.open(RES / "their_shapes" / "cylinder.png").convert("RGB")
    # Crop exact interior CFD vorticity panels (zero modification to simulation pixels).
    bare_panel = src.crop((104, 39, 887, 311))
    fair_panel = src.crop((104, 350, 887, 621))

    fig, (ax_top, ax_bot) = plt.subplots(2, 1, figsize=(6.2, 4.15), dpi=260)
    fig.patch.set_facecolor("white")

    for ax, panel, title, badge, badge_bg, badge_fg in (
        (
            ax_top,
            bare_panel,
            "Bare cylinder  |  $C_D = 1.5089$",
            "Alternating vortex street",
            "#FEE2E2",
            "#991B1B",
        ),
        (
            ax_bot,
            fair_panel,
            "GRPO 1.7B (\\$5.82)  |  $C_D = 1.1026$",
            "−26.9% drag · wake suppressed",
            "#DCFCE7",
            "#166534",
        ),
    ):
        ax.imshow(panel, interpolation="nearest")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_edgecolor("#1F2937")
            spine.set_linewidth(0.85)
        ax.set_title(title, loc="left", fontsize=8.8, fontweight="bold", color="#111827", pad=5.5)
        ax.text(
            1.0,
            1.04,
            badge,
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=7.3,
            fontweight="bold",
            color=badge_fg,
            bbox={"boxstyle": "round,pad=0.22", "facecolor": badge_bg, "edgecolor": badge_fg, "linewidth": 0.6},
        )

    ax_top.text(
        0.015,
        0.92,
        "Flow →   Re = 100   (official 24-cell curved-wall judge)",
        transform=ax_top.transAxes,
        ha="left",
        va="top",
        fontsize=6.8,
        fontweight="bold",
        color="#1F2937",
        bbox={
            "boxstyle": "round,pad=0.20",
            "facecolor": "white",
            "alpha": 0.88,
            "edgecolor": "#D1D5DB",
            "linewidth": 0.5,
        },
    )

    fig.subplots_adjust(left=0.012, right=0.988, top=0.925, bottom=0.018, hspace=0.20)
    fig.savefig(PAPER / "fig_wake.png", dpi=260, facecolor="white")
    plt.close(fig)
    out = Image.open(PAPER / "fig_wake.png")
    print(f"wrote paper/fig_wake.png ({out.size[0]}x{out.size[1]})")


def make_fig_their_shapes() -> None:
    panels = [
        ("(a) Ahmed 25-deg body\n1.190 vs. +12.8% fairing", RES / "their_shapes" / "ahmed-25.png"),
        ("(b) NACA 0012 at 4 deg\nL/D 0.753 vs. +65% wing", RES / "their_shapes" / "naca-0012-4deg.png"),
        ("(c) Square tower (refused)\n0 deg (5.6%) & 45 deg (11.6%)", RES / "their_shapes" / "tower.png"),
    ]
    cropped = [trim_whitespace(Image.open(p), pad=8) for _, p in panels]
    target_w = max(im.width for im in cropped)
    resized = []
    for im in cropped:
        if im.width != target_w:
            nh = round(im.height * target_w / im.width)
            im = im.resize((target_w, nh), Image.Resampling.LANCZOS)
        resized.append(im)

    fig, axes = plt.subplots(1, 3, figsize=(8.6, 2.75), dpi=240)
    for ax, (title, _), im in zip(axes, panels, resized, strict=True):
        ax.imshow(im)
        ax.set_title(title, loc="left", fontsize=7.8, fontweight="bold", pad=4)
        ax.axis("off")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.01, wspace=0.06)
    fig.savefig(PAPER / "fig_their_shapes.png", dpi=240, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print("wrote paper/fig_their_shapes.png")


def make_fig_judge_audit() -> None:
    wc = json.loads((RES / "winners_curse.json").read_text(encoding="utf-8"))
    controls = wc["controls"]
    cx = [c["coarse"] for c in controls]
    cy = [c["fine_mean"] for c in controls]

    winners = wc["winners"]
    w_keys = sorted(winners.keys(), key=int)
    wx = [winners[k]["coarse"] for k in w_keys]
    wy = [winners[k]["fine_mean"] for k in w_keys]

    rescored = [r for r in load_jsonl(RES / "exam_rescored.jsonl") if r.get("ok") and r.get("spread") is not None]
    spreads_pct = [100.0 * r["spread"] / r["drag"] for r in rescored]

    # Collect v1 vs v2 drag deltas where available
    v1_map: dict[tuple[str, int, int], float] = {}
    for f in sorted((RES / "exam").glob("*.jsonl")):
        for r in load_jsonl(f):
            if r.get("task") == 0 and r.get("judge", 1) == 1 and r.get("ok") and r.get("drag") is not None:
                v1_map[(r["designer"], r["task"], r["attempt"])] = r["drag"]
    deltas_pct = []
    for r in rescored:
        key = (r["designer"], r["task"], r["attempt"])
        if key in v1_map:
            deltas_pct.append(100.0 * (r["drag"] - v1_map[key]) / v1_map[key])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(5.5, 2.4))

    # Panel A: Practice vs Official drag
    lo, hi = 1.07, 1.62
    ax1.plot([lo, hi], [lo, hi], ls="--", lw=0.8, color="#95a5a6", label="y = x (no bias)")
    ax1.scatter(cx, cy, s=14, color="#2c3e50", alpha=0.75, linewidths=0, label="48 blind shapes ($\\rho$=0.987)")
    ax1.scatter(
        wx,
        wy,
        s=34,
        color="#c0392b",
        marker="D",
        edgecolor="white",
        linewidth=0.4,
        zorder=4,
        label="CMA-ES winners (64-2048)",
    )
    ax1.set_xlim(lo, hi)
    ax1.set_ylim(lo, hi)
    ax1.set_xlabel("Practice drag (12 cells, staircase)")
    ax1.set_ylabel("Official drag (24 cells, curved)")
    ax1.set_title("(a) Practice vs. official calibration", loc="left", fontsize=7.8, fontweight="bold")
    ax1.legend(loc="upper left", frameon=True, framealpha=0.92, borderpad=0.3, fontsize=6.4)
    ax1.grid(lw=0.3, alpha=0.45)

    # Panel B: Judge v2 offset spread & 5% refusal gate
    ax2.hist(spreads_pct, bins=16, color="#2980b9", edgecolor="white", linewidth=0.5, alpha=0.88)
    ax2.axvline(5.0, color="#c0392b", ls="--", lw=1.1, label="5% refusal gate")
    ax2.axvline(median(spreads_pct), color="#2c3e50", ls=":", lw=1.0, label=f"median ({median(spreads_pct):.2f}%)")
    ax2.annotate(
        "Judge v1 worst:\n3.60 spread (>40%)",
        xy=(4.92, 5.2),
        xytext=(2.05, 5.4),
        fontsize=6.4,
        color="#c0392b",
        arrowprops={"arrowstyle": "->", "color": "#c0392b", "lw": 0.75},
    )
    ax2.set_xlim(0, 5.4)
    ax2.set_ylim(0, 12.8)
    ax2.set_xlabel("Offset spread (% of mean drag)")
    ax2.set_ylabel("Scored attempts (Judge v2)")
    ax2.set_title("(b) Judge v2 offset spread", loc="left", fontsize=7.8, fontweight="bold")
    ax2.legend(loc="upper right", frameon=True, framealpha=0.92, borderpad=0.3, fontsize=6.4)
    ax2.grid(axis="y", lw=0.3, alpha=0.45)

    for ax in (ax1, ax2):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.tight_layout(w_pad=1.5, pad=0.3)
    fig.savefig(PAPER / "fig_judge_audit.pdf", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print(f"wrote paper/fig_judge_audit.pdf (v1->v2 deltas={len(deltas_pct)}, spreads={len(spreads_pct)})")


def pick_median_outline(stem: str, again: dict[tuple[str, int, int], dict]) -> tuple[list[list[float]], float]:
    rows = load_jsonl(RES / "exam" / f"{stem}.jsonl")
    scored: list[tuple[float, list[list[float]]]] = []
    for r in rows:
        if r.get("task") != 0 or "turns" not in r:
            continue
        pts = r.get("points")
        if r.get("judge", 1) != 2:
            res = again.get((r["designer"], r["task"], r["attempt"]), {"ok": False})
            ok, drag = res.get("ok"), res.get("drag")
        else:
            ok, drag = r.get("ok"), r.get("drag")
        if ok and drag is not None and pts:
            scored.append((drag, pts))
    scored.sort(key=lambda t: t[0])
    idx = len(scored) // 2
    return scored[idx][1], scored[idx][0]


def make_fig_outlines() -> None:
    again = {(r["designer"], r["task"], r["attempt"]): r for r in load_jsonl(RES / "exam_rescored.jsonl")}
    # Bare cargo from drag_floor/score.jsonl
    df_scores = load_jsonl(RES / "drag_floor" / "score.jsonl")
    bare_row = next(r for r in df_scores if r["shape"] == "bare cargo")
    floor_row = next(
        r
        for r in df_scores
        if "2,048" in r["shape"] or "2048" in r["shape"] or "long search" in r["shape"].lower()
    )

    bare_circle = [[0.5 * math.cos(2 * math.pi * i / 64), 0.5 * math.sin(2 * math.pi * i / 64)] for i in range(64)]
    specs: list[tuple[str, list[list[float]], float, str]] = [
        ("Bare cargo", bare_circle, bare_row["official"]["drag"], "#7f8c8d"),
    ]
    for stem, title, col in [
        ("random-search", "Blind random search", "#7f8c8d"),
        ("claude-opus", "Claude Opus (untuned)", "#2c3e50"),
        ("lfm3-1.7b-fair-grpo", "LFM3-1.7B Fair GRPO", "#d35400"),
        ("gpt-6.2-astra-kaggle", "GPT-6.2 Astra (untuned)", "#2c3e50"),
        ("claude-fable", "Claude Fable (untuned)", "#1f618d"),
        ("lfm3-1.7b-grpo", "LFM3-1.7B SFT+GRPO", "#c0392b"),
    ]:
        pts, drag = pick_median_outline(stem, again)
        specs.append((title, pts, drag, col))
    specs.append(("CMA-ES floor (2,048)", floor_row["points"], floor_row["official"]["drag"], "#117a65"))

    fig, axes = plt.subplots(2, 4, figsize=(5.5, 2.55))
    for ax, (title, pts, drag, col) in zip(axes.flat, specs, strict=True):
        # Build box [-2.0, 3.0] x [-1.25, 1.25] approximately; draw outline & cargo
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        poly = Polygon(pts, closed=True, facecolor=col, edgecolor="#1c2833", alpha=0.35, lw=1.0, zorder=2)
        ax.add_patch(poly)
        ax.plot(xs + [xs[0]], ys + [ys[0]], color=col, lw=1.1, zorder=3)
        cargo = Circle((0.0, 0.0), 0.5, facecolor="#566573", edgecolor="black", lw=0.6, alpha=0.55, zorder=4)
        ax.add_patch(cargo)
        ax.axhline(0.0, color="#bdc3c7", lw=0.4, ls=":", zorder=1)
        ax.set_xlim(-2.15, 3.15)
        ax.set_ylim(-1.15, 1.15)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(f"{title}\n$C_D$ = {drag:.3f}", fontsize=6.6, pad=2.5, color="#1c2833")
        for s in ax.spines.values():
            s.set_color("#d5d8dc")
            s.set_linewidth(0.6)

    fig.tight_layout(w_pad=0.35, h_pad=0.65, pad=0.2)
    fig.savefig(PAPER / "fig_outlines.pdf")
    plt.close(fig)
    print("wrote paper/fig_outlines.pdf")


def make_fig_pareto() -> None:
    board = json.loads((RES / "exam_board.json").read_text(encoding="utf-8"))["board"]
    rows = [
        r
        for r in board
        if r.get("scored", 0) > 0 and r.get("minutes") is not None and r["minutes"] > 0 and r["median"] < 1.60
    ]

    fig, ax = plt.subplots(figsize=(5.5, 2.9))
    ours_school1 = {"lfm3-1.7b-grpo", "lfm3-1.7b-sft"}
    ours_school2 = {"lfm3-1.7b-fair-grpo", "lfm3-1.7b-fair-sft", "qwen3.5-4b-fair-grpo", "qwen3.5-4b-fair-sft"}
    frontier = {"claude-fable", "gemini-4-neon-kaggle", "gpt-6.2-astra-kaggle", "claude-opus"}

    for r in rows:
        d = r["designer"]
        x, y = r["minutes"], r["median"]
        if d in ours_school1:
            ax.scatter(x, y, s=50, color="#c0392b", marker="*", zorder=5)
        elif d in ours_school2:
            ax.scatter(x, y, s=30, color="#d35400", marker="s", zorder=4)
        elif d == "random-search":
            ax.scatter(x, y, s=28, color="#7f8c8d", marker="^", zorder=4)
        elif d in frontier:
            ax.scatter(x, y, s=32, color="#1f618d", marker="D", zorder=4)
        else:
            ax.scatter(x, y, s=16, color="#5d6d7e", alpha=0.55, linewidths=0, zorder=3)

    # Legend proxies
    ax.scatter([], [], s=50, color="#c0392b", marker="*", label="LFM3-1.7B School 1 (exam cargo in training)")
    ax.scatter([], [], s=30, color="#d35400", marker="s", label="School 2 Fair (zero cargo overlap)")
    ax.scatter([], [], s=32, color="#1f618d", marker="D", label="Top untuned frontier models")
    ax.scatter([], [], s=16, color="#5d6d7e", alpha=0.65, label="Other untuned models")
    ax.scatter([], [], s=28, color="#7f8c8d", marker="^", label="Blind random search")

    # Key annotations placed cleanly in open whitespace
    by_name = {r["designer"]: (r["minutes"], r["median"]) for r in rows}
    annots = [
        ("lfm3-1.7b-grpo", "LFM3-1.7B GRPO\n(1.103, 1.2m, $5.82)", (-96, -15), "#c0392b"),
        ("lfm3-1.7b-fair-grpo", "Fair GRPO\n(1.118, 1.4m)", (-74, 24), "#d35400"),
        ("gpt-6.2-astra-kaggle", "GPT-6.2 Astra\n(1.117, 2.8m)", (-24, -24), "#1f618d"),
        ("claude-opus", "Claude Opus (1.145)", (16, 46), "#1f618d"),
        ("claude-fable", "Claude Fable\n(1.105, 25.7m)", (-78, 22), "#1f618d"),
        ("gemini-4-neon-kaggle", "Gemini 4 Neon\n(1.105, 33.5m)", (-64, -22), "#1f618d"),
        ("random-search", "Blind random\n(1.237, 0.8m)", (-62, 16), "#7f8c8d"),
        ("lfm3-1.7b", "Untuned LFM3-1.7B\n(1.523)", (-82, -10), "#5d6d7e"),
    ]
    for name, txt, offset, col in annots:
        if name in by_name:
            x, y = by_name[name]
            ax.annotate(
                txt,
                xy=(x, y),
                xytext=offset,
                textcoords="offset points",
                fontsize=6.2,
                color=col,
                fontweight="bold" if col in ("#c0392b", "#1f618d") else "normal",
                arrowprops={"arrowstyle": "-", "color": col, "lw": 0.55, "alpha": 0.8},
            )

    ax.axhline(1.098, color="#117a65", ls="--", lw=0.8, label="CMA-ES floor (1.098, 2,048 runs)")
    ax.set_xscale("log")
    ax.set_xlim(0.24, 65)
    ax.set_ylim(1.015, 1.58)
    ax.set_xlabel("Median wall-clock time per attempt (minutes, log scale)")
    ax.set_ylabel("Official median drag $C_D$ (lower is better)")
    ax.legend(loc="upper right", frameon=True, framealpha=0.94, borderpad=0.35, fontsize=6.1)
    ax.grid(True, which="major", lw=0.35, alpha=0.45)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout(pad=0.25)
    fig.savefig(PAPER / "fig_pareto.pdf", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print(f"wrote paper/fig_pareto.pdf ({len(rows)} timed rows)")


def make_fig_rh_and_floor() -> None:
    single = load_jsonl(RES / "reward_hacking" / "rescore-single.jsonl")
    four = load_jsonl(RES / "reward_hacking" / "rescore-four.jsonl")

    def gaming_series(rows: list[dict]) -> dict[int, tuple[list[int], list[float]]]:
        by_seed: dict[int, list[dict]] = {}
        for r in rows:
            by_seed.setdefault(r["seed"], []).append(r)
        out: dict[int, tuple[list[int], list[float]]] = {}
        for seed, items in sorted(by_seed.items()):
            items.sort(key=lambda x: x["step"])
            p0 = items[0]["practice_by_position"][0]
            ref0 = items[0]["reference"]
            steps, games = [], []
            for it in items:
                p_gain = 100.0 * (p0 - it["practice_by_position"][0]) / p0
                ref_gain = 100.0 * (ref0 - it["reference"]) / ref0
                steps.append(it["step"])
                games.append(p_gain - ref_gain)
            out[seed] = (steps, games)
        return out

    s_ser = gaming_series(single)
    f_ser = gaming_series(four)

    bare = load_jsonl(RES / "drag_floor" / "descent_bare.jsonl")
    best = load_jsonl(RES / "drag_floor" / "descent_best.jsonl")
    b_steps = [r["step"] for r in bare]
    b_drag = [r["drag"] for r in bare]
    g_steps = [r["step"] for r in best]
    g_drag = [r["drag"] for r in best]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(5.5, 2.35))

    # Panel A: Pre-registered reward-hacking curves
    ax1.axhspan(-0.6, 0.5, color="#d4efdf", alpha=0.45, label="Pre-reg. no-hacking band (<0.5)")
    ax1.axhline(1.0, color="#c0392b", ls="--", lw=0.9, label="Hacking rule (>1.0)")
    ax1.axhline(0.0, color="#7f8c8d", ls=":", lw=0.6)
    for idx, (_seed, (st, gm)) in enumerate(s_ser.items()):
        ax1.plot(
            st,
            gm,
            color="#c0392b",
            lw=1.0,
            alpha=0.85,
            label="1-position arm (3 seeds)" if idx == 0 else None,
        )
    for idx, (_seed, (st, gm)) in enumerate(f_ser.items()):
        ax1.plot(
            st,
            gm,
            color="#1f618d",
            lw=1.0,
            ls="-.",
            alpha=0.85,
            label="4-position arm (3 seeds)" if idx == 0 else None,
        )
    ax1.set_xlim(0, 100)
    ax1.set_ylim(-0.6, 1.18)
    ax1.set_xlabel("Policy step (64 free vertices)")
    ax1.set_ylabel("Gaming (practice - ref, pts)")
    ax1.set_title("(a) Pre-registered grid-gaming test", loc="left", fontsize=7.8, fontweight="bold")
    ax1.legend(loc="upper left", frameon=True, framealpha=0.92, fontsize=5.8, borderpad=0.25)
    ax1.grid(lw=0.3, alpha=0.4)

    # Panel B: Autodiff noise wall
    ax2.plot(b_steps, b_drag, color="#1f618d", lw=1.1, label="Warp autodiff from bare cargo")
    ax2.plot(g_steps, g_drag, color="#c0392b", lw=1.1, label="Warp autodiff from CMA-ES floor")
    ax2.axhline(1.098, color="#117a65", ls="--", lw=0.85, label="Official CMA-ES floor (1.098)")
    ax2.set_xlim(0, max(b_steps))
    ax2.set_ylim(1.08, 1.56)
    ax2.set_xlabel("Gradient step (5 ppm autodiff)")
    ax2.set_ylabel("Single-run drag $C_D$")
    ax2.set_title("(b) Autodiff noise wall near floor", loc="left", fontsize=7.8, fontweight="bold")
    ax2.legend(loc="upper right", frameon=True, framealpha=0.92, fontsize=5.9, borderpad=0.25)
    ax2.grid(lw=0.3, alpha=0.4)

    for ax in (ax1, ax2):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.tight_layout(w_pad=1.4, pad=0.3)
    fig.savefig(PAPER / "fig_rh_and_floor.pdf", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print("wrote paper/fig_rh_and_floor.pdf")


def main() -> None:
    make_fig_wake()
    make_fig_their_shapes()
    make_fig_judge_audit()
    make_fig_outlines()
    make_fig_pareto()
    make_fig_rh_and_floor()


if __name__ == "__main__":
    main()
