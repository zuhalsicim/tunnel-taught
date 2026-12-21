# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The taught designer as this page runs it, on a lent card (app.py) and on the processor (processor.py): the
model with both adapters, the paper as its prompt, and the practice judge on its answer.

Importing this module starts nothing: torch, transformers and Warp make no device context on import."""
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from tunnel_taught import exam, judge, tasks
from tunnel_taught.tasks import Task

# The base model and its revision, and the sampling, as school/designer.py has them for the exam.
BASE = "LiquidAI/LFM3-1.7B"
REVISION = "f382538cba9c99c6706a608e91c567c7b530b751"
SAMPLING = {"do_sample": True, "temperature": 1.0, "top_p": 1.0, "top_k": 0, "repetition_penalty": 1.0}
ANSWER_TOKENS = 512
ADAPTERS = "ZuhalSicim/tunnel-taught-lfm3-designer"
ADAPTERS_REVISION = "6d5f6227bb497cce46d7fca8f7ea5093250bac02"


def taught_model(device: str):
    """The base model with both adapters merged in, in the order they were trained: GRPO trained its adapter
    on the model that already had the supervised one merged in (school/train_designer.py)."""
    model = AutoModelForCausalLM.from_pretrained(BASE, revision=REVISION, dtype=torch.bfloat16,
                                                 trust_remote_code=False, use_kernels=False)
    for stage in ("sft-adapter", "grpo-adapter"):
        # On the processor: under ZeroGPU a card seems to be there, and peft would put the weights on it.
        model = PeftModel.from_pretrained(model, ADAPTERS, subfolder=stage, revision=ADAPTERS_REVISION,
                                          torch_device="cpu")
        model = model.merge_and_unload()
    return model.eval().to(device)


def tokenizer():
    """The base model's tokenizer, at the same revision."""
    return AutoTokenizer.from_pretrained(BASE, revision=REVISION, trust_remote_code=False)


@torch.no_grad()
def answer(model, tokens, task: Task, seed: int, device: str, max_time: float | None = None) -> dict:
    """The model's answer to the paper of `task`, and the practice judge's drag of the bare cargo and of the
    outline in that answer, both in one batch on `device`. `max_time` stops the model's writing after that
    many seconds; an answer cut short usually holds no outline."""
    started = time.perf_counter()
    torch.manual_seed(seed)
    # The paper as the first message of a chat, without the thinking part and without the opening token,
    # as school/designer.py renders it.
    chat = [{"role": "user", "content": exam.paper(task)}]
    prompt = tokens.apply_chat_template(chat, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    batch = tokens(prompt.removeprefix(tokens.bos_token or ""), return_tensors="pt").to(model.device)
    out = model.generate(**batch, max_new_tokens=ANSWER_TOKENS, pad_token_id=tokens.pad_token_id,
                         max_time=max_time, **SAMPLING)
    reply = tokens.decode(out[0, batch["input_ids"].shape[1]:], skip_special_tokens=True)
    answered = time.perf_counter()
    points = tasks.read_answer(reply)
    runs = judge.practice(task, [None] if points is None else [None, points], device=device)
    return {"reply": reply, "points": points, "bare": runs[0], "design": runs[1] if points is not None else None,
            "device": torch.cuda.get_device_name() if device == "cuda" else "cpu",
            "model_seconds": answered - started, "tunnel_seconds": time.perf_counter() - answered}
