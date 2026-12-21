# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Teach a small picture model to guess the practice drag of an outline in the standard tunnel.

  python school/train_guesser.py --data results/school --out guesser

The data are the outlines of scripts/school_data.py shapes, each drawn as a picture (`school.picture`) and
scored by the practice judge. Every tenth outline was held out when the data were made and is only used to
measure; the official scores of some of them hold the guesser against the score that counts.

Out come the weights as ONNX and as plain numbers for the page (web/src/school.ts reads guesser.bin), and
guesser.json with every measurement. Entry 22 of DECISIONS.md has the choices and the results.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
from scipy.stats import spearmanr
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import school  # noqa: E402

CHANNELS = (8, 16, 32, 32, 32)  # five blocks halve the picture from 64 x 192 to 2 x 6
HIDDEN = 32
VALIDATION = 5  # outlines whose index ends in 5 pick the epoch to keep; those ending in 0 are held out


class Guesser(nn.Module):
    """Five blocks of 3 x 3 convolution, ReLU and 2 x 2 max pooling, then two dense layers. It reads the
    picture and gives the logarithm of the drag, scaled (`mean` and `scale` are kept with the weights)."""

    def __init__(self) -> None:
        super().__init__()
        layers, before = [], 1
        for after in CHANNELS:
            layers += [nn.Conv2d(before, after, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2)]
            before = after
        self.features = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.Flatten(), nn.Linear(before * 2 * 6, HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, 1))
        self.register_buffer("mean", torch.zeros(()))
        self.register_buffer("scale", torch.ones(()))

    def forward(self, picture: torch.Tensor) -> torch.Tensor:
        """Pictures [batch, 1, 64, 192] of 0 and 1, drag [batch]."""
        return torch.exp(self.head(self.features(picture)).squeeze(1) * self.scale + self.mean)


def read(folder: Path) -> list[dict]:
    lines = []
    for file in sorted(folder.glob("shapes-*.jsonl")):
        lines += [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    return sorted((line for line in lines if line["drag"] is not None), key=lambda line: line["index"])


def pictures(lines: list[dict]) -> torch.Tensor:
    return torch.from_numpy(np.stack([school.picture(line["points"]) for line in lines])[:, None].astype(np.float32))


def errors(guess: np.ndarray, truth: np.ndarray) -> dict:
    percent = 100 * np.abs(guess / truth - 1)
    return {"count": len(truth), "median_error_percent": round(float(np.median(percent)), 2),
            "mean_error_percent": round(float(np.mean(percent)), 2),
            "p90_error_percent": round(float(np.percentile(percent, 90)), 2),
            "rank_correlation": round(float(spearmanr(guess, truth).statistic), 4)}


def export(model: Guesser, folder: Path) -> None:
    """ONNX for anyone, and the plain numbers in the order the page reads them."""
    model.eval()
    torch.onnx.export(model, torch.zeros(1, 1, 64, 192), folder / "guesser.onnx", input_names=["picture"],
                      output_names=["drag"], dynamic_axes={"picture": {0: "batch"}, "drag": {0: "batch"}})
    numbers = [p.detach().numpy().ravel() for p in model.parameters()]
    numbers += [model.mean.numpy().ravel(), model.scale.numpy().ravel()]
    np.concatenate(numbers).astype("<f4").tofile(folder / "guesser.bin")


def check(model: Guesser, lines: list[dict], folder: Path) -> None:
    """A few outlines with the picture and the guess this model gives them, for the page's test to hold its own
    picture and guesses against (web/tests/school.test.ts)."""
    with torch.no_grad():
        guessed = model(pictures(lines)).tolist()
    rows = [{"points": line["points"], "ones": int(school.picture(line["points"]).sum()), "guess": g}
            for line, g in zip(lines, guessed, strict=True)]
    (folder / "guesser-check.json").write_text(json.dumps(rows), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=80)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(19)
    lines = read(args.data)
    test = [line for line in lines if line["held_out"]]
    pick = [line for line in lines if not line["held_out"] and line["index"] % 10 == VALIDATION]
    learn = [line for line in lines if not line["held_out"] and line["index"] % 10 != VALIDATION]
    x_learn, x_pick, x_test = pictures(learn), pictures(pick), pictures(test)
    y_learn = torch.tensor([line["drag"] for line in learn]).log()
    model = Guesser()
    model.mean.fill_(y_learn.mean())
    model.scale.fill_(y_learn.std())
    optimiser = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, max_lr=2e-3, total_steps=args.epochs * (
        (len(learn) + 63) // 64))
    best, kept, curve = float("inf"), None, []
    for epoch in range(args.epochs):
        model.train()
        for batch in torch.randperm(len(learn)).split(64):
            loss = nn.functional.mse_loss(model(x_learn[batch]).log(), y_learn[batch])
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()
            schedule.step()
        model.eval()
        with torch.no_grad():
            guess = model(x_pick).numpy()
        score = float(np.median(np.abs(guess / np.array([line["drag"] for line in pick]) - 1)))
        curve.append({"epoch": epoch, "validation_median_error": round(score, 5)})
        if score < best:
            best, kept = score, {k: v.clone() for k, v in model.state_dict().items()}
    model.load_state_dict(kept)
    model.eval()
    with torch.no_grad():
        guess = model(x_test).numpy()
    truth = np.array([line["drag"] for line in test])
    report = {"outlines": {"learn": len(learn), "pick": len(pick), "test": len(test)},
              "parameters": sum(p.numel() for p in model.parameters()),
              "against_practice": errors(guess, truth),
              "by_kind": {kind: errors(guess[mask], truth[mask]) for kind in sorted({line["kind"] for line in test})
                          if (mask := np.array([line["kind"] == kind for line in test])).sum() > 2}}
    official = {}
    for file in sorted(args.data.glob("official-*.jsonl")):
        for row in map(json.loads, file.read_text(encoding="utf-8").splitlines()):
            if row["official"] is not None:
                official[row["index"]] = row
    scored = [k for k, line in enumerate(test) if line["index"] in official]
    if scored:
        truth = np.array([official[test[k]["index"]]["official"] for k in scored])
        report["against_official"] = {"guesser": errors(guess[scored], truth),
                                      # The practice judge itself, held against the official one on the same outlines.
                                      "practice_judge": errors(np.array([test[k]["drag"] for k in scored]), truth)}
    report["curve"] = curve
    (args.out / "guesser.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    torch.save(model.state_dict(), args.out / "guesser.pt")
    export(model, args.out)
    check(model, [next(line for line in test if line["kind"] == kind) for kind in ("family", "freehand", "exam")]
          + test[:9], args.out)
    print(json.dumps({k: v for k, v in report.items() if k != "curve"}, indent=1))


if __name__ == "__main__":
    main()
