# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The trained designer as a designer of the exam, and what training and the exam share about it: how a chat
is turned into text for the model, and how the model answers.

A language model on the board sees the paper, its own answers and the exam's feedback (`school.conversation`).
This one sees exactly that, written out with the model's own chat template, without its thinking part: the
model was trained to answer at once, and the answer is the outline."""
import sys
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tunnel_taught import exam, school  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

BASE = "LiquidAI/LFM3-1.7B"
# A fixed revision of the weights. The model also comes with code of its own, written for an older cache
# interface: under transformers 5.26 it writes nonsense from the second token on. transformers has the model
# itself (models/lfm3), so that code is never run.
REVISION = "f382538cba9c99c6706a608e91c567c7b530b751"
# Every base model the school has taught, each at a fixed revision (entry 32 adds the second). Qwen3.5-4B comes
# as a model of pictures and text; loaded as a causal language model, transformers builds its text part alone
# from the same weights, and the picture tower never enters the training.
REVISIONS = {BASE: REVISION, "Qwen/Qwen3.5-4B": "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"}
# The model's own generation settings ask for temperature 0.1 and a repetition penalty. A penalty on repeated
# tokens works against an answer that is mostly digits, and the exam asks every model at temperature 1.
SAMPLING = {"do_sample": True, "temperature": 1.0, "top_p": 1.0, "top_k": 0, "repetition_penalty": 1.0}
ANSWER_TOKENS = 512  # an outline of 24 points takes about 300


def load(name: str, dtype: torch.dtype, device: str):
    """Model and tokenizer, from the Hub at the fixed revision or from a folder of trained weights."""
    revision = {"revision": REVISIONS[name]} if name in REVISIONS else {}
    # Without use_kernels=False, transformers swaps layers for compiled kernels from the Hub as soon as the
    # model is put into training; for this model it picks a convolution kernel whose signature does not match,
    # and training stops. Plain PyTorch everywhere also keeps the exam's answers the same on every machine.
    model = AutoModelForCausalLM.from_pretrained(name, dtype=dtype, trust_remote_code=False, use_kernels=False,
                                                 **revision).to(device)
    return model, AutoTokenizer.from_pretrained(name, trust_remote_code=False, **revision)


def render(tokenizer, messages: list[dict[str, str]]) -> str:
    """The chat as the model reads it, ending where its answer begins. Without the opening token: the tokenizer
    adds it, or leaves it out, the same way in training and in the exam."""
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    return text.removeprefix(tokenizer.bos_token or "")


@torch.no_grad()
def answers(model, tokenizer, prompts: list[str], seed: int | None = None) -> list[str]:
    """One sampled answer per prompt, in one batch."""
    if seed is not None:
        torch.manual_seed(seed)
    tokenizer.padding_side = "left"
    batch = tokenizer(prompts, return_tensors="pt", padding=True).to(model.device)
    out = model.generate(**batch, max_new_tokens=ANSWER_TOKENS, pad_token_id=tokenizer.pad_token_id, **SAMPLING)
    return tokenizer.batch_decode(out[:, batch["input_ids"].shape[1]:], skip_special_tokens=True)


def designer(model, tokenizer, seed: int) -> exam.Designer:
    """The model as a designer of the exam. An attempt's number is its seed, as for the models on Kaggle."""
    torch.manual_seed(seed)

    def answer(_task: Task, paper: str, turns: list[exam.Turn]) -> str:
        chat = school.conversation(paper, [turn.reply for turn in turns], [turn.feedback for turn in turns])
        return answers(model, tokenizer, [render(tokenizer, chat)])[0]

    return answer
