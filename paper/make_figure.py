# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Figure 1 of the paper: every scored attempt on the exam's task, by designer, under the official judge.

  uv run --with matplotlib python paper/make_figure.py      writes paper/board.pdf

An attempt scored by the first judge counts with its rescore in results/exam_rescored.jsonl, as on the
board (scripts/exam_board.py). An attempt without a score is left out, as on the board.
"""
import json
from pathlib import Path
from statistics import median

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
CLIP = 1.56


def lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


again = {(r["designer"], r["task"], r["attempt"]): r for r in lines(RES / "exam_rescored.jsonl")}
drags: dict[str, list[float]] = {}
for f in sorted((RES / "exam").glob("*.jsonl")):
    for r in lines(f):
        if r["task"] != 0 or "turns" not in r:
            continue
        if r.get("judge", 1) != 2:
            r = again.get((r["designer"], r["task"], r["attempt"]), {"ok": False})
        if r.get("ok") and r.get("drag") is not None:
            drags.setdefault(f.stem, []).append(r["drag"])

# The figure must agree with the board.
board = {row["designer"]: row for row in json.loads((RES / "exam_board.json").read_text())["board"]}
for name, d in drags.items():
    assert abs(median(d) - board[name]["median"]) < 1e-5, name

NAMES = {"lfm3-1.7b-grpo": "LFM3-1.7B, SFT + GRPO (ours)", "lfm3-1.7b-sft": "LFM3-1.7B, SFT (ours)",
         "lfm3-1.7b-fair-grpo": "LFM3-1.7B, fair SFT + GRPO (ours)",
         "lfm3-1.7b-fair-sft": "LFM3-1.7B, fair SFT (ours)",
         "qwen3.5-4b-fair-grpo": "Qwen3.5-4B, fair SFT + GRPO (ours)",
         "qwen3.5-4b-fair-sft": "Qwen3.5-4B, fair SFT (ours)",
         "lfm3-1.7b": "LFM3-1.7B, as released", "qwen3.5-4b": "Qwen3.5-4B, as released",
         "random-search": "Blind random search"}
OURS = ("lfm3-1.7b", "qwen3.5-4b")  # our students at every stage, as in make_numbers.py


def label(stem: str) -> str:
    if stem in NAMES:
        return NAMES[stem]
    route = ""
    for suffix, word in (("-kaggle", " (Kaggle)"), ("-chat", " (chat app)"), ("-cerebras", " (2nd host)")):
        if stem.endswith(suffix):
            stem, route = stem[: -len(suffix)], word
    base = stem.replace("-", " ").replace("gpt ", "GPT-").replace("oss ", "oss-")
    base = " ".join(w if any(c.isdigit() for c in w) or w.isupper() else w.capitalize() for w in base.split())
    for old, new in (("5 5", "5.5"), ("Deepseek v4", "DeepSeek V4"), ("70b", "70B"), ("31b", "31B"),
                     ("GPT-oss", "gpt-oss"), ("Command A Plus", "Command A+")):
        base = base.replace(old, new)
    return base + route


order = sorted(drags, key=lambda k: median(drags[k]))
plt.rcParams.update({"font.size": 5.6, "font.family": "serif"})
fig, ax = plt.subplots(figsize=(5.5, 0.6 + 0.085 * len(order)))
for y, name in enumerate(order):
    ours = name.startswith(OURS)
    colour = "#c0392b" if ours else ("#7f8c8d" if name == "random-search" else "#2c3e50")
    xs = [min(v, CLIP) for v in drags[name]]
    ax.scatter(xs, [y] * len(xs), s=7, color=colour, alpha=0.75, linewidths=0, zorder=3)
    ax.plot([median(drags[name])] * 2, [y - 0.35, y + 0.35], color=colour, lw=1.4, zorder=4)
    if any(v > CLIP for v in drags[name]):
        ax.annotate(">", (CLIP + 0.004, y), va="center", fontsize=6, color=colour)
ax.axvline(board["random-search"]["median"], color="#7f8c8d", lw=0.6, ls=":", zorder=1)
bare = lines(RES / "exam_rescored.jsonl")[0]["bare_drag"]
ax.axvline(bare, color="black", lw=0.6, ls="--", zorder=1)
ax.text(bare - 0.003, len(order) - 0.6, "bare cargo", ha="right", va="top", fontsize=6)
ax.set_yticks(range(len(order)), [label(n) for n in order])
ax.invert_yaxis()
ax.set_xlim(1.09, CLIP + 0.02)
ax.set_xlabel("Official drag coefficient of the scored outline (lower is better)")
ax.grid(axis="x", lw=0.3, alpha=0.5)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.tight_layout(pad=0.3)
fig.savefig(ROOT / "paper" / "board.pdf")
print(f"{len(order)} designers, {sum(map(len, drags.values()))} attempts -> paper/board.pdf")
