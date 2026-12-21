# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""A taught designer rebuilt from its adapters as school/train_designer.py built it before the exam: the base at
its pinned revision, the supervised adapter merged in, then (for the GRPO stage) the GRPO adapter merged in.

  python school/rebuild_designer.py Qwen/Qwen3.5-4B taught/qwen/designer grpo models/qwen3.5-4b-fair-grpo
"""
import argparse
import sys
from pathlib import Path

import torch
from peft import PeftModel

sys.path.insert(0, str(Path(__file__).resolve().parent))
from designer import load  # noqa: E402

STAGES = ("sft", "grpo")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", help="Hub name of the base model")
    parser.add_argument("adapters", type=Path, help="folder with sft-adapter/ and grpo-adapter/")
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("out", type=Path)
    parser.add_argument("--dtype", default="float16", help="as in training: float16 on a T4")
    parser.add_argument("--device", default="cuda:0")
    args = parser.parse_args()
    model, tokenizer = load(args.base, getattr(torch, args.dtype), args.device)
    for stage in STAGES[: STAGES.index(args.stage) + 1]:
        model = PeftModel.from_pretrained(model, args.adapters / f"{stage}-adapter").merge_and_unload()
    model.save_pretrained(args.out)
    tokenizer.save_pretrained(args.out)
