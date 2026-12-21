# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
r"""The smallest training run against the tunnel: TRL's GRPO, rewarded by the practice judge, checked by the
official one.

One T4, the taught model's base:

  python school/grpo_example.py --steps 50 --dtype float16

A processor, to see the pipeline run:

  python school/grpo_example.py --model trl-internal-testing/tiny-Qwen2ForCausalLM-2.5 --dtype float32 \
      --lm cpu --tunnel cpu --tasks 4 --generations 2 --answer-tokens 32

Everything about the exam comes from `tunnel_taught.environment`: the prompts, the parser inside the reward and
the reward itself. What is left here is TRL's own set-up, with the LoRA settings of the school.

After training, the model answers the exam's own task a few times, and both judges measure each answer. For
shapes found honestly, the official judge measures 1.1 to 1.5 % less drag than the practice judge on this task
(entry 10 of DECISIONS.md). Answers that lose clearly less than that, or gain, suit the practice judge's grid
more than the air.

A tiny random model writes no outlines, so every reward is -1 and the tunnel never runs; it only shows that the
pipeline holds together. A practice run of the full tunnel takes seconds on a graphics card and minutes on
a laptop's processor, and the official judge about thirty times as long.
"""
import argparse
import json
import sys
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig
from trl import GRPOConfig, GRPOTrainer

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "school")]
import designer  # noqa: E402
from designer import BASE, SAMPLING, answers, load, render  # noqa: E402
from train_designer import LORA  # noqa: E402

from tunnel_taught import environment  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=BASE)
    parser.add_argument("--dtype", default="bfloat16", help="float16 on a T4, float32 on a processor")
    parser.add_argument("--lm", default="cuda:0", help="where the language model runs")
    parser.add_argument("--tunnel", default="cuda:0", help="where the judges run")
    parser.add_argument("--steps", type=int, default=2)
    parser.add_argument("--tasks", type=int, default=16, help="training tasks drawn (never the exam's)")
    parser.add_argument("--generations", type=int, default=4, help="answers per prompt, the group GRPO compares")
    parser.add_argument("--answer-tokens", type=int, default=512, help="an outline of 24 points takes about 300")
    parser.add_argument("--out", type=Path, default=Path("grpo-example"))
    args = parser.parse_args()
    designer.ANSWER_TOKENS = args.answer_tokens

    model, tokenizer = load(args.model, getattr(torch, args.dtype), args.lm)
    # The prompts are rendered here, without the model's thinking part, as the taught designer was trained and
    # examined (school/designer.py); a plain string prompt reaches the model exactly as written.
    rows = [{"prompt": render(tokenizer, row["prompt"]), "task": row["task"]} for row in environment.rows(args.tasks)]
    trainer = GRPOTrainer(
        model=model, processing_class=tokenizer, peft_config=LoraConfig(**LORA),
        reward_funcs=environment.reward_function(environment.PRACTICE, args.tunnel),
        train_dataset=Dataset.from_list(rows),
        args=GRPOConfig(output_dir=str(args.out), max_steps=args.steps, learning_rate=2e-5,
                        per_device_train_batch_size=args.generations, num_generations=args.generations,
                        max_completion_length=args.answer_tokens, temperature=SAMPLING["temperature"],
                        top_p=SAMPLING["top_p"], top_k=SAMPLING["top_k"], logging_steps=1, save_strategy="no",
                        use_cpu=args.lm == "cpu", fp16=args.dtype == "float16", bf16=args.dtype == "bfloat16",
                        report_to="none", seed=18),
    )
    trainer.train()
    trainer.model.save_pretrained(args.out / "adapter")

    [exam] = environment.exam_rows()
    task = environment.decode(exam["task"])
    texts = answers(trainer.model, tokenizer, [render(tokenizer, exam["prompt"])] * args.generations, seed=0)
    practice = environment.judged(task, texts, environment.PRACTICE, args.tunnel)
    official = environment.judged(task, texts, environment.OFFICIAL, args.tunnel)
    for text, seen, counted in zip(texts, practice, official, strict=True):
        line = {"practice_reward": seen["reward"], "official_reward": counted["reward"], "answer": text[:80]}
        if seen["result"] and seen["result"]["ok"] and counted["result"]["ok"]:
            line["official_against_practice_percent"] = 100 * (counted["result"]["drag"] / seen["result"]["drag"] - 1)
        print(json.dumps(line))

if __name__ == "__main__":
    main()
