"""Everything the designer needs on one graphics card: training, the exam for each stage, and official scores
for the drag guesser's held-out shapes.

  python school/run_all.py --out designer --tar designer.tar --where "Colab"

Run from the repository's root, on a card with bfloat16 (A100, L4, H100). school/modal_run.py and
colab/school_train.ipynb call this.
"""
import argparse
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = (("LiquidAI/LFM3-1.7B", "lfm3-1.7b"), ("sft-model", "lfm3-1.7b-sft"), ("model", "lfm3-1.7b-grpo"))
# The merged models are rebuilt at home from the base and the two adapters, and the trainers' checkpoints hold
# optimiser states: neither goes into the tar, which keeps it to a few hundred megabytes.
LEFT_OUT = {"sft", "grpo", "sft-model", "model"}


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
    parser.add_argument("--where", required=True, help="the machine, as the board names it")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    run = {"cwd": ROOT, "check": True}
    # Official scores of the guesser's held-out shapes, every kind, on the same card beside the training.
    shapes = sorted((ROOT / "results" / "school").glob("shapes-*.jsonl"))
    with (out / "official-mixed.jsonl").open("w") as scored:
        judging = subprocess.Popen([sys.executable, "scripts/school_data.py", "official", "--limit",
                                    "12" if args.smoke else "240", "--device", "cuda:0"],
                                   stdin=subprocess.PIPE, stdout=scored, cwd=ROOT)
        # A scorer that stops early closes its end of the pipe. Its exit status is collected below, and the
        # training goes on.
        try:
            judging.stdin.write(b"".join(path.read_bytes() for path in shapes))
            judging.stdin.close()
        except BrokenPipeError:
            pass
        # One card for the language model and the tunnel.
        card = ["--dtype", "bfloat16", "--lm", "cuda:0", "--tunnel", "cuda:0"]
        subprocess.run([sys.executable, "school/train_designer.py", "--data", "results/school", "--out", str(out),
                        "--steps", str(args.steps), "--hours", str(args.hours), *card,
                        *(["--smoke"] if args.smoke else [])], **run)
        (out / "attempts").mkdir(exist_ok=True)
        for model, name in MODELS:
            weights = model if "/" in model else str(out / model)
            with (out / "attempts" / f"{name}.jsonl").open("w") as lines:
                code = subprocess.run([sys.executable, "school/sit_exam.py", weights, name, "--attempts",
                                       "1" if args.smoke else "10", "--where", args.where, *card],
                                      stdout=lines, cwd=ROOT).returncode
            failed(out / "attempts" / f"{name}.failed", code)
        failed(out / "official-mixed.failed", judging.wait())
    trackio = Path.home() / ".cache" / "huggingface" / "trackio"
    with tarfile.open(args.tar, "w") as tar:
        tar.add(out, arcname="designer",
                filter=lambda info: None if info.name.partition("/")[2].split("/")[0] in LEFT_OUT else info)
        if trackio.exists():
            tar.add(trackio, arcname="designer/trackio")
    print(f"{args.tar}: {args.tar.stat().st_size} bytes", flush=True)


if __name__ == "__main__":
    main()
