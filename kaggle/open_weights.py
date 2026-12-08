"""Attempts at the exam by an open-weights model that runs inside a Kaggle notebook with two T4 cards: their
practice half, as kaggle/attempt.py gives it for the models behind Kaggle's proxy.

  python open_weights.py unsloth/Qwen4-35B-A3B-GGUF UD-IQ3_XXS qwen4-35b-a3b-iq3xxs-t4 0 1

arguments: repository, quantization, row name, first attempt, number of attempts. One JSON line per attempt.

Some models have no free endpoint, and their weights are open. llama.cpp is built here with CUDA, the model is
served over its OpenAI-style chat endpoint on the two cards, and the exam talks to it through the same
`designers.chat_model` as to every hosted model. The cards hold the model, so the practice runs go to the
processor, as on the proxy's notebook, and home replays them there (scripts/score_exam.py).

A copy of a model in fewer bits is not the model, and the row's name says which copy sat (DECISIONS.md,
entry 28).
"""
import json
import platform
import subprocess
import sys
import time
import urllib.request
from dataclasses import asdict
from pathlib import Path

import numpy as np
import warp as wp
from huggingface_hub import snapshot_download

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from tunnel_taught import designers, exam, judge  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING  # the lines of the attempts are all this script prints on stdout
DEVICE = "cpu"
PORT = 8080
CONTEXT = 65536  # tokens of the whole chat; the thinking of earlier replies is not sent back
REPLY = 32768  # tokens of one reply, thinking included
WAIT = 4 * 3600.0  # seconds for one reply: a T4 writes tens of tokens a second, and the model may think long
LLAMA_CPP = "https://github.com/ggml-org/llama.cpp"


def log(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def build() -> tuple[Path, str]:
    """llama-server built with CUDA for the T4, and the commit of llama.cpp it was built from."""
    source = Path("/tmp/llama.cpp")
    subprocess.run(["git", "clone", "--quiet", "--depth", "1", LLAMA_CPP, str(source)], check=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source, check=True, capture_output=True, text=True)
    subprocess.run(["cmake", "-B", "build", "-DGGML_CUDA=ON", "-DCMAKE_CUDA_ARCHITECTURES=75",
                    "-DLLAMA_CURL=OFF", "-DCMAKE_BUILD_TYPE=Release"], cwd=source, check=True,
                   stdout=subprocess.DEVNULL)
    # Two compilers at a time: with no limit, the CUDA files ran Kaggle's memory out and the build never ended.
    subprocess.run(["cmake", "--build", "build", "--target", "llama-server", "-j", "2"], cwd=source, check=True,
                   stdout=subprocess.DEVNULL)
    return source / "build/bin/llama-server", commit.stdout.strip()


def serve(server: Path, weights: Path) -> subprocess.Popen:
    """The server on both cards; it answers once the model is loaded. llama.cpp splits the model over the
    cards and fits the layers and the context to their memory by itself."""
    first = sorted(weights.rglob("*00001-of-*.gguf"))[0]
    process = subprocess.Popen([str(server), "-m", str(first), "--port", str(PORT), "-c", str(CONTEXT),
                                "--flash-attn", "on", "--jinja"],
                               stdout=sys.stderr, stderr=sys.stderr)
    for _ in range(3600):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5) as response:
                if response.status == 200:
                    return process
        except OSError:
            pass
        if process.poll() is not None:
            raise RuntimeError(f"llama-server ended with {process.returncode}")
        time.sleep(1)
    raise TimeoutError("llama-server did not load the model in an hour")


def attempt(model: str, name: str, number: int, provenance: dict) -> dict:
    chat = designers.chat_model(f"http://127.0.0.1:{PORT}/v1/chat/completions", model, "none", timeout=WAIT,
                                max_tokens=REPLY)
    thinking = 0.0

    def designer(task: Task, paper: str, turns: list[exam.Turn]) -> str:
        nonlocal thinking
        start = time.perf_counter()
        try:
            return chat(task, paper, turns)
        finally:
            thinking += time.perf_counter() - start
            log(f"{name} {number}: answer {len(turns) + 1} after {time.perf_counter() - start:.0f} s")

    turns: list[exam.Turn] = []
    try:
        outcome = exam.practise(Task(), designer, device=DEVICE, turns=turns)
    except (OSError, KeyError, ValueError) as error:  # as in scripts/run_exam.py: the line names it
        outcome = {"ok": False, "error": f"{type(error).__name__}: {error}",
                   "unfinished": [asdict(turn) for turn in turns]}
    sat = {**provenance, "judge": judge.VERSION, "thinking_seconds": round(thinking, 1)}
    return {"designer": name, "task": 0, "attempt": number, "sat": sat, **outcome}


if __name__ == "__main__":
    repository, quantization, name, first, count = sys.argv[1:6]
    weights = Path(snapshot_download(repository, allow_patterns=[f"{quantization}/*"], local_dir="/tmp/weights"))
    server, llama_commit = build()
    process = serve(server, weights)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True)
    cards = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                           text=True).stdout.split("\n")
    provenance = {"where": "Kaggle notebook", "device": DEVICE, "model": f"{repository}:{quantization}",
                  "served_by": f"llama.cpp {llama_commit}", "cards": [card for card in cards if card],
                  "commit": commit.stdout.strip(), "python": platform.python_version(), "numpy": np.__version__,
                  "warp": wp.__version__}
    try:
        for number in range(int(first), int(first) + int(count)):
            print(json.dumps(attempt(quantization, name, number, provenance)), flush=True)
    finally:
        process.terminate()
