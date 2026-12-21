# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Ask the taught designer: LFM3-1.7B with the adapters of the school answers one exam paper, and the
practice judge measures its outline against the bare cargo.

Runs as a Hugging Face Space on ZeroGPU. A card is lent for one call at a time, to a worker process forked
from the web process, and only inside a function marked `spaces.GPU`. The model is put on "cuda" here at
module scope, which ZeroGPU turns into weights that wait on disk for the worker. Warp starts its runtime
only on first use, which is inside that function; importing it here makes no CUDA context. When no card
can be had for a call, because the visitor's daily card time is used up or the call fails, the same model
answers on the processor, in a process of its own (processor.py)."""
import dataclasses
import json
import subprocess
import sys
import traceback
from pathlib import Path

import designer
import gradio as gr
import numpy as np
import spaces
from spaces.zero.errors import ZeroGPUQuotaExceeded

from tunnel_taught import exam, judge, tasks
from tunnel_taught.tasks import Task

HERE = Path(__file__).parent
# The exam draws its tasks after the first one with this seed (exam_tasks in scripts/run_exam.py).
EXAM_SEED = 2026
DRAWN = 5
RANDOM = "A random task, drawn the same way"
CHOICES = ["Task 0: the exam's own task"] + [f"Task {n}: drawn by the exam's rule" for n in range(1, DRAWN + 1)]
SPACE = "https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-designer-demo"
DESK = "https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk"
# One answer per fixed task, as this page showed it (record.py). It is on show before anybody asks, so a
# visitor without card time left still sees the model at work.
RECORDED = json.loads((HERE / "recorded.json").read_text(encoding="utf-8"))


def exam_tasks() -> list[Task]:
    """The standard tunnel, then the tasks the exam would draw next, as scripts/run_exam.py draws them."""
    rng = np.random.default_rng(EXAM_SEED)
    return [Task()] + [tasks.sample(rng) for _ in range(DRAWN)]


TASKS = exam_tasks()
model = designer.taught_model("cuda")
tokens = designer.tokenizer()
# Started now, so its copy of the model is loaded before the first visitor needs it.
processor = subprocess.Popen([sys.executable, str(HERE / "processor.py")], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, text=True)
# The largest seed the page takes: torch takes seeds up to 2**64 - 1, and a few billion are plenty.
SEEDS = 2**32 - 1


# A call took 5 to 10 seconds on 7 December 2026. A short duration leaves more of a visitor's daily card time.
@spaces.GPU(duration=30)
def on_card(task: Task, seed: int) -> dict:
    """The answer and its practice drags, on the card lent for this call."""
    return designer.answer(model, tokens, task, seed, "cuda")


def on_processor(task: Task, seed: int) -> dict:
    """The answer and its practice drags, from the process that runs them on the processor. The page asks it
    one question at a time (concurrency_limit=1 on its event)."""
    processor.stdin.write(json.dumps({"task": dataclasses.asdict(task), "seed": seed}) + "\n")
    processor.stdin.flush()
    line = processor.stdout.readline()
    if not line:
        raise gr.Error("The designer on the processor has stopped. Please try again later.")
    found = json.loads(line)
    if "error" in found:
        raise gr.Error(f"The designer on the processor could not answer: {found['error']}")
    return found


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
              f"{answer['tunnel_seconds']:.1f} s, " + (
                  "on the Space's processor." if answer["device"] == "cpu"
                  else f"on the card ZeroGPU lent for this call ({answer['device']})."))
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
            "again.*")
    return task, exam.paper(task), picture, f"{note}\n\n{told}", outline, reply


def displayed(task: Task, answer: dict) -> tuple[str, str, str, str]:
    """The drawing, the practice judge's verdict, the outline as JSON and the model's reply."""
    points = answer["points"]
    outline = json.dumps(points) if points is not None else ""
    return drawing(task, points), verdict(answer), outline, answer["reply"]


def ask(task: Task, seed: float) -> tuple[str, str, str, str, dict | None]:
    """Ask the taught designer for one outline on a lent card and measure it with the practice judge.

    Args:
        task: The task whose paper the model reads.
        seed: The seed of the sampling.

    Returns:
        The drawing as SVG, the practice judge's verdict, the outline as JSON, the model's reply, and the
        question for the processor: None when the card answered. Otherwise the verdict says that the
        processor will answer, and the event after this one (`ask_processor`) asks it this very task and
        seed, whatever the page shows by then.
    """
    try:
        return *displayed(task, on_card(task, int(seed))), None
    except Exception as error:  # noqa: BLE001  no card for this call: the processor answers, and the visitor is told why
        if isinstance(error, ZeroGPUQuotaExceeded):
            why = (f"Your card time at Hugging Face is used up for today; visitors signed in at "
                   f"[huggingface.co]({SPACE}) get more.")
        else:
            why = "The call for a card did not succeed."
            traceback.print_exc()
        slower = (f"**This answer runs on the Space's processor, which takes about two minutes.** {why} The "
                  "model and the practice judge are the same as on a card.")
        return drawing(task, None), slower, "", "", {"task": task, "seed": int(seed), "why": why}


def ask_processor(question: dict | None) -> tuple[str, str, str, str]:
    """The answer on the Space's processor, when `ask` could have no card for it; nothing otherwise.

    Args:
        question: The task and seed `ask` was given, and why no card could be had; None when the card
            answered.

    Returns:
        The drawing as SVG, the practice judge's verdict, the outline as JSON and the model's reply.
    """
    if question is None:
        return gr.skip(), gr.skip(), gr.skip(), gr.skip()
    task = question["task"]
    picture, told, outline, reply = displayed(task, on_processor(task, question["seed"]))
    return picture, f"*On the Space's processor.* {question['why']}\n\n{told}", outline, reply


def held(asking: bool) -> tuple[gr.Button, gr.Dropdown]:
    """The button and the choice of task, locked while a question is out and open again once it is answered,
    so an answer always belongs to the task on show and no later answer is overwritten by an earlier one."""
    return gr.Button(interactive=not asking), gr.Dropdown(interactive=not asking)


with gr.Blocks(title="Tunnel-Taught: ask the taught designer") as demo:
    gr.Markdown(
        "# Ask the taught designer\n"
        "LFM3-1.7B, a small open language model, taught by a wind tunnel alone: first on the best shapes an "
        "optimiser found, then by reinforcement with the tunnel's drag as the only reward. Pick a task, read "
        "the paper the model reads, and ask it for a fairing around the cargo. It answers once here; in the "
        "exam it has eight practice runs with feedback before its best shape is scored.\n\n"
        "The model learned on tasks drawn like these, with another seed than the exam's. Seven of its "
        "training tasks are the exam's own tunnel at a lower Reynolds number, and four of those are task 5 "
        "here, so task 5 is not new to it. Tasks 1 to 4 are.\n\n"
        "Each answer borrows a graphics card at Hugging Face for a few seconds, from a daily allowance per "
        f"visitor. Visitors signed in at [huggingface.co]({SPACE}) get more of it. With none left, the "
        "processor answers instead, in about two minutes.\n\n"
        "[The project](https://zuhalsicimkaradavut.com/tunnel-taught/) · "
        "[The code and every result](https://github.com/zuhalsicim/tunnel-taught) · "
        f"[The model](https://huggingface.co/{designer.ADAPTERS})"
    )
    first, paper, shown_picture, shown_told, shown_outline, shown_reply = chosen(CHOICES[0])
    task = gr.State(first)
    with gr.Row():
        choice = gr.Dropdown([*CHOICES, RANDOM], value=CHOICES[0], label="Task")
        seed = gr.Number(value=0, precision=0, minimum=0, maximum=SEEDS, label="Seed")
    shown = gr.Textbox(paper, label="The paper the model reads", lines=12, interactive=False)
    button = gr.Button("Ask for an outline", variant="primary")
    picture = gr.HTML(shown_picture)
    told = gr.Markdown(shown_told)
    outline = gr.Textbox(shown_outline, label="The outline, as JSON", buttons=["copy"], interactive=False)
    gr.Markdown(f"For the official score of an outline for task 0, paste it at the [official desk]({DESK}).")
    reply = gr.Textbox(shown_reply, label="The model's reply, as it wrote it", lines=4, interactive=False)
    question = gr.State(None)

    choice.change(chosen, choice, [task, shown, picture, told, outline, reply])
    # The card and the processor are two events with a queue each, one question at a time in each: two
    # workers that compile the tunnel's kernel at once would share one cache folder, and the processor reads
    # its questions in turn. A visitor waiting for the processor holds no place in the card's queue.
    button.click(
        lambda: held(True), None, [button, choice], queue=False, api_visibility="private"
    ).then(
        ask, [task, seed], [picture, told, outline, reply, question], api_name="ask", concurrency_limit=1
    ).then(
        ask_processor, question, [picture, told, outline, reply], concurrency_limit=1, api_visibility="private"
    ).then(
        lambda: held(False), None, [button, choice], queue=False, api_visibility="private"
    )

if __name__ == "__main__":
    demo.launch()
