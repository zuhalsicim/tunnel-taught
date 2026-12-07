"""Sit the exam: one designer makes several attempts at each task. One JSON line per attempt.

  python scripts/run_exam.py random-search --attempts 5 > results/exam/random-search.jsonl
  python scripts/run_exam.py gemini-3.8-flash --attempts 5 > results/exam/gemini-3.8-flash.jsonl
  python scripts/run_exam.py gemini-3.8-flash --first 5 --attempts 5 >> results/exam/gemini-3.8-flash.jsonl
  python scripts/run_exam.py my-name --desk desk/my-name --attempts 1 > results/exam/my-name.jsonl
  python scripts/run_exam.py my-name --desk desk/my-name --practice-device cpu >> results/exam/my-name.jsonl

Hosted models are reached over their OpenAI-style chat endpoints. Their keys are read from the environment
and never written anywhere. With --desk the designer is a person or an agent: each question appears as a file
in a folder per task and attempt, the answer is saved next to it, and result.txt tells the outcome.
"""
import argparse
import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
import warp as wp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tunnel_taught import designers, exam, judge, tasks  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
# Endpoint: address, name of its key in the environment, answer length to ask for (None: the endpoint's own).
GEMINI = ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "GEMINI_API_KEY", None)
COHERE = ("https://api.cohere.ai/compatibility/v1/chat/completions", "COHERE_API_KEY", None)
NVIDIA = ("https://integrate.api.nvidia.com/v1/chat/completions", "NVIDIA_API_KEY", None)
HUGGING_FACE = ("https://router.huggingface.co/v1/chat/completions", "HF_TOKEN", None)
# Workers AI stops an answer after 256 tokens unless a length is asked for.
CLOUDFLARE = ("https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions", "CLOUDFLARE_AI_TOKEN",
              4096)
CEREBRAS = ("https://api.cerebras.ai/v1/chat/completions", "CEREBRAS_API_KEY", None)
# An open-weights model served for one sitting by scripts/serve_modal.py: the address of its tunnel, and the key
# made for the sitting.
MODAL = ("{endpoint}/v1/chat/completions", "OPEN_WEIGHTS_KEY", None)
# Name on the board: endpoint and the model's name there. Only models that answered the paper on a free
# allowance are listed: within two minutes until entry 28, within the 300 seconds `chat_model` waits since.
HOSTED = {
    "gemini-3.8-flash": (GEMINI, "gemini-3.8-flash"),
    "gemini-4-hydrogen": (GEMINI, "gemini-4-hydrogen"),
    "command-a-plus": (COHERE, "command-a-plus-05-2026"),
    "nemotron-3-ultra": (NVIDIA, "nvidia/nemotron-3-ultra-550b-a55b"),
    "kimi-k3.1-pro-nvidia": (NVIDIA, "moonshotai/kimi-k3.1-pro"),
    "deepseek-v4-pro": (HUGGING_FACE, "deepseek-ai/DeepSeek-V4-Pro"),
    "gpt-oss-120b": (CLOUDFLARE, "@cf/openai/gpt-oss-120b"),
    "llama-4-scout": (CLOUDFLARE, "@cf/meta/llama-4-scout-17b-16e-instruct"),
    "llama-3.3-70b": (CLOUDFLARE, "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
    "mistral-small-3.1": (CLOUDFLARE, "@cf/mistralai/mistral-small-3.1-24b-instruct"),
    # The same open model as gpt-oss-120b above, served by a second host.
    "gpt-oss-120b-cerebras": (CEREBRAS, "gpt-oss-120b"),
    # At its default this model thinks past its whole answer length and never answers (entry 13). At the
    # reasoning effort of REASONING below it answers the paper in seconds (entry 28).
    "qwen-3.8-27b-cerebras-medium": (CEREBRAS, "qwen-3.8-27b"),
    # Full weights in bf16 on one H200, at the model's default reasoning effort (entry 28).
    "qwen4-35b-a3b-modal": (MODAL, "Qwen/Qwen4-35B-A3B"),
}
# The endpoint's reasoning_effort, for the few rows that sit at another one than the endpoint's default. The
# row's name says which.
REASONING = {"qwen-3.8-27b-cerebras-medium": "medium"}
# Seconds to wait for one reply, where a model thinks longer than the 300 of `chat_model`.
PATIENCE = {"qwen4-35b-a3b-modal": 1800.0}


def exam_tasks(count: int) -> list[Task]:
    """The standard tunnel first, then tasks drawn with a fixed seed, so every designer gets the same set."""
    rng = np.random.default_rng(2026)
    return [Task()] + [tasks.sample(rng) for _ in range(count - 1)]


def designer(name: str, attempt: int, desk: Path | None) -> exam.Designer:
    """The designer for one attempt. `desk` is the folder of that attempt, for a designer who answers through files."""
    if desk:
        return designers.desk(desk)
    if name == "random-search":
        return designers.random_search(seed=attempt)
    (url, key, length), model = HOSTED[name]
    url = url.format(account=os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""),
                     endpoint=os.environ.get("OPEN_WEIGHTS_URL", ""))
    return designers.chat_model(url, model, os.environ[key], timeout=PATIENCE.get(name, 300.0), max_tokens=length,
                                effort=REASONING.get(name))


def narrated(designer: exam.Designer, label: str) -> exam.Designer:
    """The same designer, with one line on the terminal for every answer the exam has judged. A slow endpoint
    and a stuck one look the same without it."""

    def narrating(task: Task, paper: str, turns: list[exam.Turn]) -> str:
        if turns:
            print(f"{label}, answer {len(turns)}: {turns[-1].feedback}", file=sys.stderr, flush=True)
        return designer(task, paper, turns)

    return narrating


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("designer", help=f"random-search, {', '.join(HOSTED)}, or any name together with --desk")
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--first", type=int, default=0, help="number of the first attempt, to add attempts to a file")
    parser.add_argument("--tasks", type=int, default=1)
    parser.add_argument("--desk", type=Path, help="folder through which a person or an agent answers")
    parser.add_argument("--practice-device", help="device of the practice runs, such as cpu while the graphics card "
                        "is shared; the official judge stays on the default device, as on every route")
    args = parser.parse_args()
    if not args.desk and args.designer not in ("random-search", *HOSTED):
        parser.error(f"no designer called {args.designer}")
    for number, task in enumerate(exam_tasks(args.tasks)):
        # Before anybody sits: a task whose bare cargo the official judge gives no drag ends the run here,
        # and not after a designer has used its runs or a desk has been laid out. `score` reads the same number.
        exam.bare_cargo(task, None, judge.OFFICIAL_CELLS)
        for attempt in range(args.first, args.first + args.attempts):
            label = f"{args.designer}, task {number}, attempt {attempt}"
            # A task of its own folder: the answers to one task must never be read as answers to the next.
            desk = args.desk / f"task-{number}" / f"attempt-{attempt}" if args.desk else None
            # Made outside the try: a desk in use or a missing key ends the run and is no lost attempt.
            sitter = narrated(designer(args.designer, attempt, desk), label)
            start = time.perf_counter()
            turns: list[exam.Turn] = []
            try:
                # `exam.sit` in two halves, so that each half can run on its own device.
                result = exam.score(task, exam.practise(task, sitter, device=args.practice_device, turns=turns))
            except (OSError, KeyError, ValueError) as error:  # the endpoint failed or answered in another shape
                # No "turns" in this line, so the board counts the attempt as lost. What the designer had
                # answered until then is kept all the same.
                result = {"ok": False, "error": f"{type(error).__name__}: {error}",
                          "unfinished": [asdict(turn) for turn in turns]}
            # The device of the practice runs is named, so that a replay runs where the drags were measured
            # (entry 15). Without the entry they ran on the default device.
            where = {"practice_device": args.practice_device} if args.practice_device else {}
            print(json.dumps({"designer": args.designer, "task": number, "attempt": attempt,
                              "seconds": round(time.perf_counter() - start, 1), **where, **result}), flush=True)
            if desk:
                if "turns" in result:
                    outcome = (f"Official drag {result['drag']:.4f}. The bare cargo has {result['bare_drag']:.4f}."
                               if result["ok"] else f"No score: {result['error']}.")
                    last = f"{result['turns'][-1]['feedback']}\n{outcome}\n"
                else:  # nobody should go on waiting at a desk whose attempt is over
                    last = f"The attempt ended early and has no score. {result['error']}\n"
                try:
                    designers.lay(desk / "result.txt", last)
                except OSError as error:
                    # The line above is the record. A desk in disorder must not stop the next attempt.
                    print(f"{label}: result.txt was not written. {type(error).__name__}: {error}",
                          file=sys.stderr, flush=True)
