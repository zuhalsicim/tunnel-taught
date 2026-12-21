# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Everything the designer needs on one or two graphics cards: training, the exam for each stage, and official
scores for the drag guesser's held-out shapes.

  python school/run_all.py --out designer --tar designer.tar --where "Colab"
  python school/run_all.py --out qwen --tar qwen.tar --where "Kaggle (NVIDIA T4)" --model Qwen/Qwen3.5-4B \
      --name qwen3.5-4b --suffix -fair --data results/school/fair --no-lone-cargo --dtype float16 --batch 2 \
      --lm cuda:1 --tunnel cuda:1 --sit-on cuda:1 --no-guesser

Run from the repository's root. With its defaults it is the run of entry 20, on a card with bfloat16 (A100, L4,
H100); entry 32 ran it once per student, each on one of Kaggle's two T4 cards, as in the second line.
school/modal_run.py, colab/school_train.ipynb and kaggle/school_2.py call this.
"""
import argparse
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "school"))
from designer import BASE  # noqa: E402

# The merged models are rebuilt at home from the base and the two adapters, and the trainers' checkpoints hold
# optimiser states: neither goes into the tar, which keeps it to a few hundred megabytes.
LEFT_OUT = {"sft", "grpo", "sft-model", "model"}
STAGES = ("base", "sft", "grpo")


def failed(note: Path, code: int) -> None:
    """A sitting or the official scorer that stopped must not cost the training: everything is still packed,
    and the failure is written next to the lines, which may then be partial."""
    if code:
        note.write_text(f"exit status {code}\n", encoding="utf-8")
        print(f"{note.name}: exit status {code}", file=sys.stderr, flush=True)
    else:  # a note left by an earlier run in the same folder is no longer true
        note.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tar", type=Path, required=True)
    parser.add_argument("--steps", type=int, default=300, help="GRPO steps")
    parser.add_argument("--hours", type=float, default=4.0, help="the most time GRPO may take")
    parser.add_argument("--smoke", action="store_true", help="a few minutes, to find mistakes early")
    parser.add_argument("--sft-steps", type=int, default=-1, help="stop the supervised stage early (a probe)")
    parser.add_argument("--attempts", type=int, default=10, help="attempts of each stage that sits")
    parser.add_argument("--where", required=True, help="the machine, as the board names it")
    parser.add_argument("--model", default=BASE, help="the base model, a key of designer.REVISIONS")
    parser.add_argument("--name", default="lfm3-1.7b", help="the base model's row on the board")
    parser.add_argument("--suffix", default="", help="put between the row's name and its stage, as in -fair-sft")
    parser.add_argument("--data", default="results/school", help="folder with the search's lines")
    parser.add_argument("--no-lone-cargo", dest="lone_cargo", action="store_false")
    parser.add_argument("--dtype", default="bfloat16", help="float16 on a card without bfloat16 (T4)")
    parser.add_argument("--batch", type=int, default=8, help="answers per forward pass in training")
    parser.add_argument("--checkpointing", action="store_true", help="gradient checkpointing in training")
    parser.add_argument("--sft-batch", help="lessons per pass in the supervised stage (school/train_designer.py)")
    parser.add_argument("--generation-batch", help="answers generated at once in GRPO (school/train_designer.py)")
    parser.add_argument("--lm", default="cuda:0", help="card of the language model in training")
    parser.add_argument("--tunnel", default="cuda:0", help="card of the practice judge in training")
    parser.add_argument("--sit", default=",".join(STAGES), help="the stages that sit the exam")
    parser.add_argument("--sit-on", default="cuda:0",
                        help="cards for the sittings; with two, two stages sit side by side, each on its own card")
    parser.add_argument("--no-guesser", dest="guesser", action="store_false",
                        help="leave out the official scores of the drag guesser's shapes (entry 22 has them)")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    run = {"cwd": ROOT, "check": True}
    judging = None
    if args.guesser:  # official scores of the guesser's held-out shapes, every kind, on the card of the tunnel
        shapes = sorted((ROOT / "results" / "school").glob("shapes-*.jsonl"))
        scored = (out / "official-mixed.jsonl").open("w")
        judging = subprocess.Popen([sys.executable, "scripts/school_data.py", "official", "--limit",
                                    "12" if args.smoke else "240", "--device", args.tunnel],
                                   stdin=subprocess.PIPE, stdout=scored, cwd=ROOT)
        # A scorer that stops early closes its end of the pipe. Its exit status is collected below, and the
        # training goes on.
        try:
            judging.stdin.write(b"".join(path.read_bytes() for path in shapes))
            judging.stdin.close()
        except BrokenPipeError:
            pass
    subprocess.run([sys.executable, "school/train_designer.py", "--data", args.data, "--out", str(out),
                    "--model", args.model, "--steps", str(args.steps), "--hours", str(args.hours),
                    "--dtype", args.dtype, "--lm", args.lm, "--tunnel", args.tunnel, "--batch", str(args.batch),
                    "--sft-steps", str(args.sft_steps), *(["--checkpointing"] if args.checkpointing else []),
                    *(["--sft-batch", args.sft_batch] if args.sft_batch else []),
                    *(["--generation-batch", args.generation_batch] if args.generation_batch else []),
                    *([] if args.lone_cargo else ["--no-lone-cargo"]), *(["--smoke"] if args.smoke else [])], **run)
    (out / "attempts").mkdir(exist_ok=True)
    weights = {"base": args.model, "sft": str(out / "sft-model"), "grpo": str(out / "model")}
    cards = args.sit_on.split(",")
    waiting = [stage for stage in STAGES if stage in args.sit.split(",")]
    while waiting:  # as many sittings at once as there are cards, each with its model and tunnel on one card
        sitting = []
        for card, stage in zip(cards, waiting, strict=False):
            name = args.name if stage == "base" else f"{args.name}{args.suffix}-{stage}"
            lines = (out / "attempts" / f"{name}.jsonl").open("w")
            sitting.append((name, lines, subprocess.Popen(
                [sys.executable, "school/sit_exam.py", weights[stage], name, "--attempts",
                 "1" if args.smoke else str(args.attempts), "--where", args.where, "--dtype", args.dtype, "--lm", card,
                 "--tunnel", card], stdout=lines, cwd=ROOT)))
        waiting = waiting[len(sitting):]
        for name, lines, job in sitting:
            failed(out / "attempts" / f"{name}.failed", job.wait())
            lines.close()
    if judging:
        failed(out / "official-mixed.failed", judging.wait())
        scored.close()
    trackio = Path.home() / ".cache" / "huggingface" / "trackio"
    with tarfile.open(args.tar, "w") as tar:
        tar.add(out, arcname="designer",
                filter=lambda info: None if info.name.partition("/")[2].split("/")[0] in LEFT_OUT else info)
        if trackio.exists():
            tar.add(trackio, arcname="designer/trackio")
    print(f"{args.tar}: {args.tar.stat().st_size} bytes", flush=True)


if __name__ == "__main__":
    main()
