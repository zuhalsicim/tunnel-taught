# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Sit the exam: one designer makes several attempts at each task. One JSON line per attempt.

  python scripts/run_exam.py random-search --attempts 5 > results/exam/random-search.jsonl
  python scripts/run_exam.py gemini-3.8-flash --attempts 5 > results/exam/gemini-3.8-flash.jsonl
  python scripts/run_exam.py gemini-3.8-flash --first 5 --attempts 5 >> results/exam/gemini-3.8-flash.jsonl
  python scripts/run_exam.py my-name --desk desk/my-name --attempts 1 > results/exam/my-name.jsonl
  python scripts/run_exam.py my-name --desk desk/my-name --practice-device cpu >> results/exam/my-name.jsonl
  python scripts/run_exam.py my-model --chat https://my.host/v1/chat/completions my-model-id
      --practice-device cpu --official-desk --by my-github-name > results/exam/my-model.jsonl   (one line)

Hosted models are reached over their OpenAI-style chat endpoints. Their keys are read from the environment
and never written anywhere. With --desk the designer is a person or an agent: each question appears as a file
in a folder per task and attempt, the answer is saved next to it, and result.txt tells the outcome.
With --chat the designer is any model behind an OpenAI-style chat endpoint; its key is read from CHAT_API_KEY.

An entry for the open board (DECISIONS.md, entry 34) runs its practice on a processor, takes its official
scores from the official desk instead of a graphics card of its own, and names who entered it with --by.
scripts/check_entry.py then checks the file as the board's workflow will.
"""
import argparse
import json
import os
import sys
import time
import urllib.parse
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import warp as wp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tunnel_taught import designers, entry, exam, judge, tasks  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
DESK_WAIT = 600  # seconds between two questions to an official desk that gave no answer
DESK_PATIENCE = 24 * 3600  # seconds: ZeroGPU fills up a visitor's allowance for its cards again within a day
# Endpoint: address, name of its key in the environment, answer length to ask for (None: the endpoint's own).
GEMINI = ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "GEMINI_API_KEY", None)
COHERE = ("https://api.cohere.ai/compatibility/v1/chat/completions", "COHERE_API_KEY", None)
NVIDIA = ("https://integrate.api.nvidia.com/v1/chat/completions", "NVIDIA_API_KEY", None)
HUGGING_FACE = ("https://router.huggingface.co/v1/chat/completions", "HF_TOKEN", None)
# Workers AI stops an answer after 256 tokens unless a length is asked for.
CLOUDFLARE = ("https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions", "CLOUDFLARE_AI_TOKEN",
              4096)
CEREBRAS = ("https://api.cerebras.ai/v1/chat/completions", "CEREBRAS_API_KEY", None)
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
}
# The endpoint's reasoning_effort, for the few rows that sit at another one than the endpoint's default. The
# row's name says which.
REASONING = {"qwen-3.8-27b-cerebras-medium": "medium"}
# Seconds to wait for one reply, where an endpoint is often slower than the 300 of `chat_model` (entry 28).
PATIENCE = {"kimi-k3.1-pro-nvidia": 1800.0}


def exam_tasks(count: int) -> list[Task]:
    """The standard tunnel first, then tasks drawn with a fixed seed, so every designer gets the same set."""
    rng = np.random.default_rng(2026)
    return [Task()] + [tasks.sample(rng) for _ in range(count - 1)]


def designer(name: str, attempt: int, desk: Path | None, chat: list[str] | None = None) -> exam.Designer:
    """The designer for one attempt. `desk` is the folder of that attempt, for a designer who answers through
    files; `chat` the address and model name of an endpoint that is not among the hosted ones."""
    if desk:
        return designers.desk(desk)
    if chat:
        return designers.chat_model(chat[0], chat[1], os.environ.get("CHAT_API_KEY", ""))
    if name == "random-search":
        return designers.random_search(seed=attempt)
    (url, key, length), model = HOSTED[name]
    url = url.format(account=os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""))
    return designers.chat_model(url, model, os.environ[key], timeout=PATIENCE.get(name, 300.0), max_tokens=length,
                                effort=REASONING.get(name))


def safe_for_a_key(url: str) -> bool:
    """Whether a key may go to this address: over https, or over plain http to this machine only."""
    parts = urllib.parse.urlsplit(url)
    return parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1", "::1"))


def scored_at_desk(task: Task, practised: dict, measure: exam.Measure, label: str) -> tuple[dict, float]:
    """`exam.score` at the official desk, asked again while the desk gives no answer, such as when the
    allowance for its card is used up. The designer is not asked again: its practice is over, and a desk
    that is away is no fault of the attempt. Returns the result and the seconds spent waiting for the desk:
    its failed questions and the pauses between them."""
    # A deadline on the clock, not a number of tries: a question can itself take minutes before it fails.
    begun = time.monotonic()
    while True:
        tried = time.monotonic()
        try:
            return exam.score(task, practised, measure=measure), tried - begun
        except entry.DeskError as error:
            if time.monotonic() + DESK_WAIT > begun + DESK_PATIENCE:
                break
            print(f"{label}: {error}. Asking the desk again in {DESK_WAIT // 60} minutes.", file=sys.stderr, flush=True)
            time.sleep(DESK_WAIT)
    # Not a lost attempt: the practice half is printed, whole, so that nothing the designer did is gone.
    sys.exit(f"{label}: the desk gave no answer for a day. The practice half of the attempt:\n{json.dumps(practised)}")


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
    parser.add_argument("designer", help=f"random-search, {', '.join(HOSTED)}, "
                        "or any name together with --desk or --chat")
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--first", type=int, default=0, help="number of the first attempt, to add attempts to a file")
    parser.add_argument("--tasks", type=int, default=1)
    parser.add_argument("--desk", type=Path, help="folder through which a person or an agent answers")
    parser.add_argument("--practice-device", help="device of the practice runs, such as cpu while the graphics card "
                        "is shared; the official judge stays on the default device, as on every route")
    parser.add_argument("--chat", nargs=2, metavar=("URL", "MODEL"),
                        help="a model behind an OpenAI-style chat endpoint; its key is read from CHAT_API_KEY")
    parser.add_argument("--official-desk", action="store_true",
                        help="official scores from the official desk on Hugging Face, not from a card here; "
                        "a token in HF_TOKEN gives more card time than the allowance for visitors")
    parser.add_argument("--by", help="GitHub name of whoever enters the designer on the open board")
    args = parser.parse_args()
    if args.desk and args.chat:
        parser.error("a designer answers at a desk or at an endpoint, not both")
    # The key goes with every question. Over plain http it would cross the network readable on the way.
    if args.chat and not safe_for_a_key(args.chat[0]):
        parser.error("--chat takes an https address, or a plain http one on this machine")
    if args.by and (not entry.NAME.fullmatch(args.designer) or args.designer in entry.RESERVED):
        parser.error(f"{args.designer!r} is no name for the open board: small letters, digits, dots and dashes, "
                     f"and none of {sorted(entry.RESERVED)}")
    if not (args.desk or args.chat) and args.designer not in ("random-search", *HOSTED):
        parser.error(f"no designer called {args.designer}")
    measure = entry.desk(os.environ.get("HF_TOKEN")) if args.official_desk else None
    # The day in UTC, as the check reads it: a local date can be a day ahead of the checker's.
    entered = {"entry": {"by": args.by, "date": datetime.now(UTC).date().isoformat()}} if args.by else {}
    for number, task in enumerate(exam_tasks(args.tasks)):
        if args.official_desk and number:
            parser.error("the official desk scores the first task only")
        # Before anybody sits: a task whose bare cargo the official judge gives no drag ends the run here,
        # and not after a designer has used its runs or a desk has been laid out. `score` reads the same number.
        if measure is None:
            exam.bare_cargo(task, None, judge.OFFICIAL_CELLS)
        for attempt in range(args.first, args.first + args.attempts):
            label = f"{args.designer}, task {number}, attempt {attempt}"
            # A task of its own folder: the answers to one task must never be read as answers to the next.
            desk = args.desk / f"task-{number}" / f"attempt-{attempt}" if args.desk else None
            # Made outside the try: a desk in use or a missing key ends the run and is no lost attempt.
            sitter = narrated(designer(args.designer, attempt, desk, args.chat), label)
            start, waited = time.perf_counter(), 0.0
            turns: list[exam.Turn] = []
            try:
                # `exam.sit` in two halves, so that each half can run on its own device.
                practised = exam.practise(task, sitter, device=args.practice_device, turns=turns)
                if measure is None:
                    result, waited = exam.score(task, practised), 0.0
                else:
                    result, waited = scored_at_desk(task, practised, measure, label)
            except (OSError, KeyError, ValueError) as error:  # the endpoint failed or answered in another shape
                # No "turns" in this line, so the board counts the attempt as lost. What the designer had
                # answered until then is kept all the same.
                result = {"ok": False, "error": f"{type(error).__name__}: {error}",
                          "unfinished": [asdict(turn) for turn in turns]}
            # The device of the practice runs is named, so that a replay runs where the drags were measured
            # (entry 15). Without the entry they ran on the default device.
            where = {"practice_device": args.practice_device} if args.practice_device else {}
            print(json.dumps({"designer": args.designer, "task": number, "attempt": attempt,
                              "seconds": round(time.perf_counter() - start - waited, 1), **where, **entered, **result}),
                  flush=True)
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
