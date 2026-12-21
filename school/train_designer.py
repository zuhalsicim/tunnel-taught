# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Teach a small language model to design outlines, from the tunnel alone.

  python school/train_designer.py --data results/school --out designer

Three stages, each measured on eight training tasks that the model never learns from:

1. The model as it comes (LFM3-1.7B), to know where it starts.
2. Supervised: it learns to write the outlines the optimiser found (scripts/school_data.py search). Some
   lessons show it earlier, worse outlines of the same task with the exam's feedback first, so it learns that
   the answer after feedback should be better.
3. Reinforcement (GRPO): it writes eight outlines for a paper, the practice judge runs them, and the share of
   the bare cargo's drag an outline removed is its reward. Nothing else is rewarded.

The language model and the tunnel share one card unless --lm and --tunnel name two. Every number is written to the
folder given with --out, next to the weights. Entry 20 of DECISIONS.md has the choices and the results.
"""
import argparse
import gc
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import warp as wp
from datasets import Dataset
from peft import LoraConfig
from transformers import TrainerCallback
from trl import GRPOConfig, GRPOTrainer, SFTConfig, SFTTrainer

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "school")]
import designer  # noqa: E402
from designer import BASE, SAMPLING, answers, load, render  # noqa: E402

from tunnel_taught import environment, exam, geometry, judge, school  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

wp.config.log_level = wp.LOG_WARNING
TASKS = 64  # training tasks searched by scripts/school_data.py
HELD_OUT = 8  # every eighth of them is only ever used to measure
BEST = 8  # outlines per task the model is shown in the supervised stage
SAMPLES = 8  # outlines per paper when a stage is measured, and per prompt in GRPO
VARIANTS = 6  # GRPO prompts per training task: its paper alone twice, and four times with earlier tries
LORA = {"r": 32, "lora_alpha": 64, "lora_dropout": 0.0, "target_modules": "all-linear", "task_type": "CAUSAL_LM"}


def read_search(folder: Path) -> tuple[dict[int, float], dict[int, list[dict]]]:
    """The bare cargo's practice drag and every outline tried, per training task."""
    bare, tried = {}, defaultdict(list)
    for file in sorted(folder.glob("search-*.jsonl")):
        for line in file.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if "bare" in record:
                bare[record["task"]] = record["bare"]["drag"]
                continue
            for points, drag, error in zip(record["points"], record["drag"], record["error"], strict=True):
                tried[record["task"]].append({"points": points, "drag": drag, "error": error})
    return bare, tried


def result_of(task: Task, outline: dict) -> dict:
    """The practice judge's answer for a tried outline, as `exam.feedback` reads it."""
    if outline["drag"] is None:
        unstable = outline["error"] == "the flow became unstable for this shape"
        return {"ok": False, "unstable": unstable, "error": outline["error"]}
    return {"ok": True, "drag": outline["drag"], "area": geometry.body_area(task, outline["points"]),
            "length": geometry.body_length(task, outline["points"])}


def history(task: Task, earlier: list[dict]) -> tuple[list[str], list[str]]:
    """Earlier answers and what the exam said to each, as the exam would have said it."""
    replies, said, runs = [], [], 0
    for outline in earlier:
        result = result_of(task, outline)
        runs += exam.went_through_the_tunnel(result)
        replies.append(school.answer(outline["points"]))
        said.append(exam.feedback(result, exam.BUDGET - runs))
    return replies, said


def best_outlines(tried: list[dict]) -> list[dict]:
    distinct, seen = [], set()
    for outline in sorted((o for o in tried if o["drag"] is not None), key=lambda o: o["drag"]):
        key = json.dumps(outline["points"])
        if key not in seen:
            seen.add(key)
            distinct.append(outline)
    return distinct[:BEST]


def prompt(tokenizer, task: Task, earlier: list[dict]) -> str:
    replies, said = history(task, earlier)
    return render(tokenizer, school.conversation(exam.paper(task), replies, said))


def lessons(tokenizer, drawn: list[Task], tried: dict[int, list[dict]], numbers: list[int], rng) -> Dataset:
    """Supervised examples: a paper (sometimes with worse earlier answers and their feedback) and the outline."""
    rows = []
    for number in numbers:
        task, best = drawn[number], best_outlines(tried[number])
        if not best:
            continue
        worse = [o for o in tried[number] if o["drag"] is None or o["drag"] > best[-1]["drag"]]
        for target in best:
            rows.append({"prompt": prompt(tokenizer, task, []), "completion": school.answer(target["points"])})
            earlier = rng.sample(worse, k=min(len(worse), rng.randint(1, 3)))
            rows.append({"prompt": prompt(tokenizer, task, earlier), "completion": school.answer(target["points"])})
    rng.shuffle(rows)
    return Dataset.from_list(rows)


def papers(tokenizer, drawn: list[Task], tried: dict[int, list[dict]], numbers: list[int], rng) -> Dataset:
    """Prompts for reinforcement: each training task's paper alone, and with one to three earlier tries."""
    rows = []
    for number in numbers:
        for variant in range(VARIANTS):
            earlier = [] if variant < 2 else rng.sample(tried[number], k=rng.randint(1, 3))
            rows.append({"prompt": prompt(tokenizer, drawn[number], earlier), "task": number})
    rng.shuffle(rows)
    return Dataset.from_list(rows)


def judged(drawn: list[Task], bare: dict[int, float], numbers: list[int], texts: list[str], device: str) -> list[dict]:
    """Every answer read and run by the practice judge, one batch per task; with its reward."""
    out: list[dict] = [{} for _ in texts]
    for number in set(numbers):
        mine = [k for k, n in enumerate(numbers) if n == number]
        rows = environment.judged(drawn[number], [texts[k] for k in mine], environment.PRACTICE, device, bare[number])
        for k, row in zip(mine, rows, strict=True):
            out[k] = {"task": number, **row}
    return out


def measure(model, tokenizer, drawn, bare, numbers, device: str, stage: str, folder: Path) -> dict:
    """SAMPLES outlines per held-out paper, without earlier tries. Written to <stage>.jsonl; returns a summary."""
    lines, best = [], []
    for number in numbers:
        texts = answers(model, tokenizer, [prompt(tokenizer, drawn[number], [])] * SAMPLES, seed=number)
        for k, row in enumerate(judged(drawn, bare, [number] * SAMPLES, texts, device)):
            lines.append({"stage": stage, "task": number, "sample": k, "reply": texts[k], **row})
        rewards = [line["reward"] for line in lines if line["task"] == number]
        best.append(max(rewards))
    with (folder / f"{stage}.jsonl").open("w", encoding="utf-8") as file:
        file.writelines(json.dumps(line) + "\n" for line in lines)
    ran = [line for line in lines if line["result"] and line["result"]["ok"]]
    summary = {"stage": stage, "tasks": len(numbers), "answers": len(lines),
               "outline_read": sum(line["points"] is not None for line in lines) / len(lines),
               "ran": len(ran) / len(lines),
               "mean_saved_of_runs": float(np.mean([line["reward"] for line in ran])) if ran else None,
               "best_saved_per_task_median": float(np.median(best))}
    print(json.dumps(summary), flush=True)
    return summary


def official_check(drawn, numbers, device: str, stage: str, folder: Path) -> dict:
    """The best practice outline of each held-out paper, scored again by the official judge. A model that
    learned the coarse grid and not the air would lose more between the two judges than shapes nobody chose
    (entry 10 of DECISIONS.md measures that loss for blind shapes and for an optimiser's winners)."""
    lines = [json.loads(line) for line in (folder / f"{stage}.jsonl").read_text(encoding="utf-8").splitlines()]
    rows = []
    for number in numbers:
        ran = [line for line in lines if line["task"] == number and line["result"] and line["result"]["ok"]]
        if not ran:
            continue
        best = min(ran, key=lambda line: line["result"]["drag"])
        result = judge.official(drawn[number], [best["points"]], device)[0]
        rows.append({"stage": stage, "task": number, "points": best["points"], "practice": best["result"]["drag"],
                     "official": result.get("drag"), "spread": result.get("spread"), "error": result.get("error")})
    with (folder / f"{stage}-official.jsonl").open("w", encoding="utf-8") as file:
        file.writelines(json.dumps(row) + "\n" for row in rows)
    gaps = [100 * (row["official"] / row["practice"] - 1) for row in rows if row["official"] is not None]
    summary = {"stage": stage, "check": "official", "scored": len(gaps), "of": len(rows),
               "official_against_practice_percent_mean": float(np.mean(gaps)) if gaps else None}
    print(json.dumps(summary), flush=True)
    return summary


class Deadline(TrainerCallback):
    """Ends training after `hours`, at the end of a step. A rented card stops at its time limit, and the
    weights and the measurements that follow training must still fit inside it."""

    def __init__(self, hours: float) -> None:
        self.end = time.perf_counter() + 3600 * hours

    def on_step_end(self, _args, _state, control, **_kwargs):
        if time.perf_counter() > self.end:
            control.should_training_stop = True
        return control


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True, help="folder with search-*.jsonl")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", default=BASE)
    parser.add_argument("--dtype", default="bfloat16", help="float16 on a card without bfloat16 (T4)")
    parser.add_argument("--lm", default="cuda:0", help="card of the language model")
    parser.add_argument("--tunnel", default="cuda:0", help="card of the practice judge")
    parser.add_argument("--no-lone-cargo", dest="lone_cargo", action="store_false",
                        help="the tasks of entry 32, none with the exam's cargo (search with the same flag)")
    parser.add_argument("--batch", type=int, default=8,
                        help="answers per forward pass; lower on a small card, the step stays the same size")
    parser.add_argument("--sft-batch", type=int, default=None,
                        help="lessons per pass in the supervised stage, if fewer than --batch; the step stays 16")
    parser.add_argument("--checkpointing", action="store_true",
                        help="recompute activations in the backward pass: less memory, slower steps")
    parser.add_argument("--generation-batch", type=int, default=None,
                        help="answers generated at once in GRPO, whole groups; all of a step by default")
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--sft-steps", type=int, default=-1, help="stop the supervised stage early (a probe)")
    parser.add_argument("--steps", type=int, default=200, help="GRPO steps")
    parser.add_argument("--hours", type=float, default=7.0, help="the most time GRPO may take")
    parser.add_argument("--smoke", action="store_true", help="a few minutes on a processor, to find mistakes early")
    args = parser.parse_args()
    # A step of either stage holds 16 lessons and 64 answers, so the batches must divide them.
    if args.batch < 1 or 64 % args.batch:
        parser.error("--batch must divide 64")
    if args.sft_batch is not None and (args.sft_batch < 1 or 16 % args.sft_batch):
        parser.error("--sft-batch must divide 16")
    global SAMPLES
    args.out.mkdir(parents=True, exist_ok=True)
    dtype = getattr(torch, args.dtype)
    rng = random.Random(18)
    drawn = school.training_tasks(TASKS, lone_cargo=args.lone_cargo)
    bare, tried = read_search(args.data)
    held_out = [n for n in range(TASKS) if n % HELD_OUT == HELD_OUT - 1]
    # Tasks without limits and with one cargo are drawn more than once. A copy of a held-out task is not learned from.
    learn = [n for n in range(TASKS) if drawn[n] not in {drawn[h] for h in held_out} and tried[n]]
    # A step of either stage holds the same number of examples whatever --batch is: 16 lessons, 64 answers.
    sft_steps, batch = args.sft_steps, args.batch
    sft_batch = args.sft_batch or batch
    sft_accumulation, accumulation = 16 // sft_batch, 64 // batch
    if args.smoke:
        SAMPLES, designer.ANSWER_TOKENS = 2, 48
        held_out, learn = held_out[:1], learn[:2]
        sft_steps, batch, sft_batch, sft_accumulation, accumulation, args.steps = 2, 2, 2, 1, 1, 1
    # GRPO refuses a generation batch that is not a multiple of the batch and of the group, but only when it starts,
    # after the whole supervised stage: checked here, before anything is loaded.
    generation = args.generation_batch
    if generation is not None and (generation < 1 or generation % batch or generation % SAMPLES):
        parser.error(f"--generation-batch must be a multiple of the batch ({batch}) and of the group ({SAMPLES})")
    if generation is not None and generation // SAMPLES > VARIANTS * len(learn):  # else GRPO takes no step at all
        parser.error(f"--generation-batch asks for more prompts than the {VARIANTS * len(learn)} there are")
    log = args.out / "stages.jsonl"
    log.write_text("", encoding="utf-8")

    def note(summary: dict) -> None:
        with log.open("a", encoding="utf-8") as file:
            file.write(json.dumps(summary) + "\n")

    model, tokenizer = load(args.model, dtype, args.lm)
    note(measure(model, tokenizer, drawn, bare, held_out, args.tunnel, "base", args.out))
    note(official_check(drawn, held_out, args.tunnel, "base", args.out))

    started = time.perf_counter()
    sft = SFTTrainer(
        model=model, processing_class=tokenizer, peft_config=LoraConfig(**LORA),
        train_dataset=lessons(tokenizer, drawn, tried, learn, rng),
        args=SFTConfig(output_dir=str(args.out / "sft"), num_train_epochs=args.epochs, max_steps=sft_steps,
                       learning_rate=2e-4,
                       per_device_train_batch_size=sft_batch, gradient_accumulation_steps=sft_accumulation,
                       lr_scheduler_type="cosine",
                       warmup_steps=0.05, logging_steps=1 if 0 < sft_steps < 20 else 5, save_strategy="no",
                       gradient_checkpointing=args.checkpointing, fp16=args.dtype == "float16",
                       bf16=args.dtype == "bfloat16", report_to="trackio",
                       project="tunnel-taught-school", run_name="sft", seed=18),
    )
    sft.train()
    # The adapter alone is what leaves the machine: a few dozen megabytes instead of the whole model.
    sft.model.save_pretrained(args.out / "sft-adapter")
    model = sft.model.merge_and_unload()
    note({**measure(model, tokenizer, drawn, bare, held_out, args.tunnel, "sft", args.out),
                      "minutes": round((time.perf_counter() - started) / 60, 1)})
    note(official_check(drawn, held_out, args.tunnel, "sft", args.out))
    model.save_pretrained(args.out / "sft-model")
    tokenizer.save_pretrained(args.out / "sft-model")
    # The supervised trainer holds its optimiser and buffers on the card; GRPO needs that room (Qwen3.5-4B on a T4).
    sft_history = sft.state.log_history
    del sft
    gc.collect()
    torch.cuda.empty_cache()

    def tunnel_reward(_prompts, completions, task, log_metric=None, **_) -> list[float]:
        texts = [c if isinstance(c, str) else c[0]["content"] for c in completions]
        rows = judged(drawn, bare, list(task), texts, args.tunnel)
        if log_metric:
            ran = [row for row in rows if row["result"] and row["result"]["ok"]]
            log_metric("ran", len(ran) / len(rows))
            if ran:
                log_metric("drag", float(np.mean([row["result"]["drag"] for row in ran])))
        return [row["reward"] for row in rows]

    started = time.perf_counter()
    grpo = GRPOTrainer(
        model=model, processing_class=tokenizer, reward_funcs=tunnel_reward, peft_config=LoraConfig(**LORA),
        train_dataset=papers(tokenizer, drawn, tried, learn, rng),
        args=GRPOConfig(output_dir=str(args.out / "grpo"), max_steps=args.steps, learning_rate=2e-5,
                        per_device_train_batch_size=batch, gradient_accumulation_steps=accumulation,
                        num_generations=SAMPLES, generation_batch_size=args.generation_batch,
                        max_completion_length=512, temperature=SAMPLING["temperature"], top_p=SAMPLING["top_p"],
                        top_k=SAMPLING["top_k"], repetition_penalty=SAMPLING["repetition_penalty"],
                        mask_truncated_completions=True, logging_steps=1, gradient_checkpointing=args.checkpointing,
                        save_strategy="steps", save_steps=50,
                        fp16=args.dtype == "float16", bf16=args.dtype == "bfloat16", report_to="trackio",
                        project="tunnel-taught-school",
                        run_name="grpo", seed=18, log_completions=False),
        callbacks=[Deadline(args.hours)],
    )
    grpo.train()
    grpo.model.save_pretrained(args.out / "grpo-adapter")
    model = grpo.model.merge_and_unload()
    note({**measure(model, tokenizer, drawn, bare, held_out, args.tunnel, "grpo", args.out),
          "minutes": round((time.perf_counter() - started) / 60, 1)})
    note(official_check(drawn, held_out, args.tunnel, "grpo", args.out))
    model.save_pretrained(args.out / "model")
    tokenizer.save_pretrained(args.out / "model")
    (args.out / "history.json").write_text(json.dumps({"sft": sft_history,
                                                       "grpo": grpo.state.log_history}), encoding="utf-8")


if __name__ == "__main__":
    main()
