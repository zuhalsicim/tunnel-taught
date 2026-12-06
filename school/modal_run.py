"""The designer's training and its exam on one graphics card at Modal, the same steps as kaggle/school-train.

  modal run school/modal_run.py --revision <commit> --out designer.tar
  modal run school/modal_run.py --revision <commit> --out smoke.tar --smoke   (a few minutes, to find mistakes)

What the run makes comes back to this machine as one tar file, streamed in pieces: the measurements, the
attempts, the training logs and the two LoRA adapters, not the merged models. Nothing is stored at Modal, and no
token of any other service goes there. Weights are put on the Hub from here.
"""
import io
import subprocess
import sys
import tarfile
from pathlib import Path

import modal

GPU = "A100-40GB"
PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "trackio==0.46.0", "datasets", "accelerate",
            "warp-lang==1.20.0", "numpy==2.5.5", "cma", "torch==2.15.0"]
image = modal.Image.debian_slim(python_version="3.13").apt_install("git").pip_install(*PACKAGES)
app = modal.App("tunnel-taught-school", image=image)
PIECE = 64 * 2**20


@app.function(gpu=GPU, timeout=7 * 3600, cpu=4, memory=32768)
def train(revision: str, steps: int, hours: float, smoke: bool):
    repo, out = Path("/root/tunnel-taught"), Path("/root/designer")
    subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(repo)], check=True)
    subprocess.run(["git", "checkout", "--quiet", revision], cwd=repo, check=True)
    run = {"cwd": repo, "check": True}
    out.mkdir()
    # Official scores of the drag guesser's held-out shapes, every kind, on the same card beside the training.
    shapes = " ".join(str(f) for f in sorted((repo / "results" / "school").glob("shapes-*.jsonl")))
    judging = subprocess.Popen(f"cat {shapes} | {sys.executable} scripts/school_data.py official "
                               f"--limit {12 if smoke else 240} --device cuda:0 > {out}/official-mixed.jsonl",
                               shell=True, cwd=repo)
    # One card for the language model and the tunnel. bfloat16, which a T4 does not have.
    card = ["--lm", "cuda:0", "--tunnel", "cuda:0"]
    short = ["--smoke"] if smoke else []
    attempts = "1" if smoke else "10"
    subprocess.run([sys.executable, "school/train_designer.py", "--data", "results/school", "--out", str(out),
                    "--dtype", "bfloat16", "--steps", str(steps), "--hours", str(hours), *card, *short], **run)
    (out / "attempts").mkdir(exist_ok=True)
    for model, name in (("LiquidAI/LFM3-1.7B", "lfm3-1.7b"), (out / "sft-model", "lfm3-1.7b-sft"),
                        (out / "model", "lfm3-1.7b-grpo")):
        with (out / "attempts" / f"{name}.jsonl").open("w") as lines:
            subprocess.run([sys.executable, "school/sit_exam.py", str(model), name, "--attempts", attempts,
                            "--dtype", "bfloat16", *card], stdout=lines, **run)
    judging.wait()
    trackio = Path.home() / ".cache" / "huggingface" / "trackio"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        # The merged models are rebuilt at home from the base and the two adapters, and the trainers' checkpoints
        # hold optimiser states: neither comes back, so the file stays small enough to stream.
        left_out = {"sft", "grpo", "sft-model", "model"}
        tar.add(out, arcname="designer",
                filter=lambda info: None if info.name.partition("/")[2].split("/")[0] in left_out else info)
        if trackio.exists():
            tar.add(trackio, arcname="designer/trackio")
    data = buffer.getvalue()
    for start in range(0, len(data), PIECE):
        yield data[start:start + PIECE]


@app.local_entrypoint()
def main(revision: str, out: str = "designer.tar", steps: int = 300, hours: float = 4.0, smoke: bool = False):
    with open(out, "wb") as file:
        for piece in train.remote_gen(revision, steps, hours, smoke):
            file.write(piece)
    print(f"{out}: {Path(out).stat().st_size} bytes")
