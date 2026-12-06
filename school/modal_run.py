"""The designer's training and its exam on one Modal graphics card: school/run_all.py, with the result streamed back.

  modal run school/modal_run.py --revision <commit> --out designer.tar
  modal run school/modal_run.py --revision <commit> --out smoke.tar --smoke   (a few minutes, to find mistakes)

Nothing is stored at Modal, and no token of any other service goes there. Weights are put on the Hub from here.
"""
import subprocess
from pathlib import Path

import modal

PACKAGES = ["trl==1.19.0", "transformers==5.26.0", "peft==0.22.0", "trackio==0.46.0", "datasets", "accelerate",
            "warp-lang==1.20.0", "numpy==2.5.5", "cma", "torch==2.15.0"]
image = modal.Image.debian_slim(python_version="3.13").apt_install("git").pip_install(*PACKAGES)
app = modal.App("tunnel-taught-school", image=image)
PIECE = 64 * 2**20


@app.function(gpu="A100-40GB", timeout=7 * 3600, cpu=4, memory=32768)
def train(revision: str, steps: int, hours: float, smoke: bool):
    repo, tar = Path("/root/tunnel-taught"), Path("/root/designer.tar")
    subprocess.run(["git", "clone", "--quiet", "https://github.com/zuhalsicim/tunnel-taught", str(repo)], check=True)
    subprocess.run(["git", "checkout", "--quiet", revision], cwd=repo, check=True)
    subprocess.run(["python", "school/run_all.py", "--out", "/root/designer", "--tar", str(tar), "--steps", str(steps),
                    "--hours", str(hours), *(["--smoke"] if smoke else [])], cwd=repo, check=True)
    with tar.open("rb") as file:
        while piece := file.read(PIECE):
            yield piece


@app.local_entrypoint()
def main(revision: str, out: str = "designer.tar", steps: int = 300, hours: float = 4.0, smoke: bool = False):
    with open(out, "wb") as file:
        for piece in train.remote_gen(revision, steps, hours, smoke):
            file.write(piece)
    print(f"{out}: {Path(out).stat().st_size} bytes")
