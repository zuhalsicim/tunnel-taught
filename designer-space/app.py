"""Ask the taught designer: LFM3-1.7B with the adapters of the school answers one exam paper, and the
practice judge measures its outline against the bare cargo.

Runs as a Hugging Face Space on ZeroGPU. A card is lent for one call at a time, to a worker process forked
from the web process, and only inside a function marked `spaces.GPU`. The model is put on "cuda" here at
module scope, which ZeroGPU turns into weights that wait on disk for the worker. Warp starts its runtime
only on first use, which is inside that function; importing it here makes no CUDA context."""
import json
import time
from pathlib import Path

import gradio as gr
import numpy as np
import spaces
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
# The exam draws its tasks after the first one with this seed (exam_tasks in scripts/run_exam.py).
EXAM_SEED = 2026
DRAWN = 5
RANDOM = "A random task, drawn the same way"
CHOICES = ["Task 0: the exam's own task"] + [f"Task {n}: drawn by the exam's rule" for n in range(1, DRAWN + 1)]
DESK = "https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk"
# One answer per fixed task, as this page showed it (record.py). It is on show before anybody asks, so a
# visitor without card time left still sees the model at work.
RECORDED = json.loads((Path(__file__).parent / "recorded.json").read_text(encoding="utf-8"))


def exam_tasks() -> list[Task]:
    """The standard tunnel, then the tasks the exam would draw next, as scripts/run_exam.py draws them."""
    rng = np.random.default_rng(EXAM_SEED)
    return [Task()] + [tasks.sample(rng) for _ in range(DRAWN)]


def taught_model():
    """The base model with both adapters merged in, in the order they were trained: GRPO trained its adapter
    on the model that already had the supervised one merged in (school/train_designer.py)."""
    model = AutoModelForCausalLM.from_pretrained(BASE, revision=REVISION, dtype=torch.bfloat16,
                                                 trust_remote_code=False, use_kernels=False)
    for stage in ("sft-adapter", "grpo-adapter"):
        # On the processor: ZeroGPU says a card is there, and peft would put the adapter's weights on it.
        model = PeftModel.from_pretrained(model, ADAPTERS, subfolder=stage, revision=ADAPTERS_REVISION,
                                          torch_device="cpu")
        model = model.merge_and_unload()
    return model.eval().to("cuda")


TASKS = exam_tasks()
model = taught_model()
tokenizer = AutoTokenizer.from_pretrained(BASE, revision=REVISION, trust_remote_code=False)


# A call took 5 to 9 seconds on 7 December 2026. A short duration leaves more of a visitor's daily card time.
@spaces.GPU(duration=30)
@torch.no_grad()
def design(task: Task, seed: int) -> dict:
    """The model's answer to the paper of `task`, and the practice judge's drag of the bare cargo and of the
    outline in that answer, both in one batch on the lent card."""
    started = time.perf_counter()
    torch.manual_seed(seed)
    # The paper as the first message of a chat, without the thinking part and without the opening token,
    # as school/designer.py renders it.
    chat = [{"role": "user", "content": exam.paper(task)}]
    prompt = tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    batch = tokenizer(prompt.removeprefix(tokenizer.bos_token or ""), return_tensors="pt").to(model.device)
    out = model.generate(**batch, max_new_tokens=ANSWER_TOKENS, pad_token_id=tokenizer.pad_token_id, **SAMPLING)
    reply = tokenizer.decode(out[0, batch["input_ids"].shape[1]:], skip_special_tokens=True)
    answered = time.perf_counter()
    points = tasks.read_answer(reply)
    runs = judge.practice(task, [None] if points is None else [None, points], device="cuda")
    return {"reply": reply, "points": points, "bare": runs[0], "design": runs[1] if points is not None else None,
            "card": torch.cuda.get_device_name(), "model_seconds": answered - started,
            "tunnel_seconds": time.perf_counter() - answered}


def drawing(task: Task, points: list[list[float]] | None) -> str:
    """The build box, the cargo and the outline as an SVG, x to the right and y up, wind from the left."""
    scale, margin = 60, 0.5
    left, top = task.x_min - margin, task.y_max + margin
    width, height = (task.x_max - task.x_min + 2 * margin) * scale, (2 * task.y_max + 2 * margin) * scale

    def at(x: float, y: float) -> str:
        return f"{(x - left) * scale:.1f},{(top - y) * scale:.1f}"

    box = (f'<rect x="{margin * scale}" y="{margin * scale}" width="{(task.x_max - task.x_min) * scale}" '
           f'height="{2 * task.y_max * scale}" fill="none" stroke="currentColor" stroke-dasharray="6 6" '
           'opacity="0.5"/>')
    wind = f'<text x="6" y="{height / 2 + 5}" fill="currentColor" font-size="16">wind &#8594;</text>'
    outline = ""
    if points:
        outline = (f'<polygon points="{" ".join(at(x, y) for x, y in points)}" fill="#3b82f6" fill-opacity="0.45" '
                   'stroke="#2563eb" stroke-width="2"/>')
    cargo = "".join(f'<circle cx="{(x - left) * scale:.1f}" cy="{(top - y) * scale:.1f}" r="{d / 2 * scale:.1f}" '
                    'fill="#6b7280" stroke="currentColor"/>' for x, y, d in task.cargos)
    return (f'<svg viewBox="0 0 {width:.0f} {height:.0f}" style="width:100%;max-width:{width:.0f}px" '
            f'xmlns="http://www.w3.org/2000/svg">{box}{wind}{outline}{cargo}</svg>')


def verdict(answer: dict) -> str:
    """What the practice judge said, in words."""
    bare, result = answer["bare"]["drag"], answer["design"]
    timing = (f"The model wrote for {answer['model_seconds']:.1f} s and the tunnel ran for "
              f"{answer['tunnel_seconds']:.1f} s, on the card ZeroGPU lent for this call ({answer['card']}).")
    if result is None:
        found = "The reply holds no outline the exam can read."
    elif result.get("unstable"):
        found = f"The flow became unstable around this outline, so it has no drag. The bare cargo: **{bare:.4f}**."
    elif not result["ok"]:
        found = f"The exam refuses this outline: {result['error']}. The bare cargo: **{bare:.4f}**."
    else:
        found = (f"| | Practice drag |\n|---|---|\n| The bare cargo | {bare:.4f} |\n"
                 f"| With the model's outline | **{result['drag']:.4f}** |\n\n"
                 f"The outline removes **{1 - result['drag'] / bare:.1%}** of the bare cargo's drag. "
                 f"Body area {result['area']:.3f}, length {result['length']:.2f}.")
    judged = (f"Judged by the **practice judge**: {judge.PRACTICE_CELLS} cells per cargo diameter, one position "
              "on the grid. It is quick and good enough to search with, not to rank with.")
    return "\n\n".join([found, judged, timing])


def chosen(choice: str) -> tuple[Task, str, str, str, str, str]:
    """The task a choice names, its paper, and the recorded answer to it, if there is one. A random task is
    drawn here, so the paper on show is the one the model is asked."""
    task = tasks.sample(np.random.default_rng()) if choice == RANDOM else TASKS[CHOICES.index(choice)]
    if choice not in RECORDED["answers"]:
        return task, exam.paper(task), drawing(task, None), "", "", ""
    picture, told, outline, reply = RECORDED["answers"][choice]
    note = (f"*A recorded answer: seed {RECORDED['seed']}, asked on {RECORDED['date']}. The button asks the model "
            "again and borrows a card.*")
    return task, exam.paper(task), picture, f"{note}\n\n{told}", outline, reply


def ask(task: Task, seed: float) -> tuple[str, str, str, str]:
    """Ask the taught designer for one outline and measure it with the practice judge.

    Args:
        task: The task whose paper the model reads.
        seed: The seed of the sampling.

    Returns:
        The drawing as SVG, the practice judge's verdict, the outline as JSON and the model's reply.
    """
    answer = design(task, int(seed))
    points = answer["points"]
    outline = json.dumps(points) if points else ""
    return drawing(task, points), verdict(answer), outline, answer["reply"]


with gr.Blocks(title="Tunnel-Taught: ask the taught designer") as demo:
    gr.Markdown(
        "# Ask the taught designer\n"
        "LFM3-1.7B, a small open language model, taught by a wind tunnel alone: first on the best shapes an "
        "optimiser found, then by reinforcement with the tunnel's drag as the only reward. Pick a task, read "
        "the paper the model reads, and ask it for a fairing around the cargo. It answers once here; in the "
        "exam it has eight practice runs with feedback before its best shape is scored.\n\n"
        "The model learned on tasks drawn like these, never on the tasks drawn with the exam's seed, and seven "
        "of its training tasks are the exam's own tunnel at a lower Reynolds number.\n\n"
        "Each call borrows a graphics card at Hugging Face for a few seconds. Visitors signed in to Hugging Face "
        "get more calls a day than visitors who are not.\n\n"
        "[The project](https://zuhalsicimkaradavut.com/tunnel-taught/) · "
        "[The code and every result](https://github.com/zuhalsicim/tunnel-taught) · "
        f"[The model]({'https://huggingface.co/' + ADAPTERS})"
    )
    first, paper, shown_picture, shown_told, shown_outline, shown_reply = chosen(CHOICES[0])
    task = gr.State(first)
    with gr.Row():
        choice = gr.Dropdown([*CHOICES, RANDOM], value=CHOICES[0], label="Task")
        seed = gr.Number(value=0, precision=0, minimum=0, label="Seed")
    shown = gr.Textbox(paper, label="The paper the model reads", lines=12, interactive=False)
    button = gr.Button("Ask for an outline", variant="primary")
    picture = gr.HTML(shown_picture)
    told = gr.Markdown(shown_told)
    outline = gr.Textbox(shown_outline, label="The outline, as JSON", buttons=["copy"], interactive=False)
    gr.Markdown(f"For the official score of an outline for task 0, paste it at the [official desk]({DESK}).")
    reply = gr.Textbox(shown_reply, label="The model's reply, as it wrote it", lines=4, interactive=False)

    choice.change(chosen, choice, [task, shown, picture, told, outline, reply])
    # One call at a time: two workers that compile the tunnel's kernel at once would share one cache folder.
    button.click(ask, [task, seed], [picture, told, outline, reply], api_name="ask", concurrency_limit=1)

if __name__ == "__main__":
    demo.launch()
