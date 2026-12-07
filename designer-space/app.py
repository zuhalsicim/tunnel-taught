"""Ask the taught designer: LFM3-1.7B with the adapters of the school answers one exam paper, and the
practice judge measures its outline against the bare cargo.

Runs as a Hugging Face Space on ZeroGPU. A card is lent for one call at a time, to a worker process forked
from the web process, and only inside a function marked `spaces.GPU`. The model is put on "cuda" here at
module scope, which ZeroGPU turns into weights that wait on disk for the worker. Warp starts its runtime
only on first use, which is inside that function; importing it here makes no CUDA context. A visitor with
no card time left can ask the same model on the processor, in a process of its own (processor.py)."""
import dataclasses
import json
import subprocess
import sys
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


# A call took 5 to 10 seconds on 7 December 2026. A short duration leaves more of a visitor's daily card time.
@spaces.GPU(duration=30)
def on_card(task: Task, seed: int) -> dict:
    """The answer and its practice drags, on the card lent for this call."""
    return designer.answer(model, tokens, task, seed, "cuda")


def on_processor(task: Task, seed: int) -> dict:
    """The answer and its practice drags, from the process that runs them on the processor. The page sends it
    one question at a time (concurrency_limit=1 on its button)."""
    processor.stdin.write(json.dumps({"task": dataclasses.asdict(task), "seed": seed}) + "\n")
    processor.stdin.flush()
    line = processor.stdout.readline()
    if not line:
        raise gr.Error("The designer on the processor has stopped. Please try again later.")
    return json.loads(line)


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


def ask(task: Task, seed: float) -> tuple[str, str, str, str]:
    """Ask the taught designer for one outline on a lent card and measure it with the practice judge.

    Args:
        task: The task whose paper the model reads.
        seed: The seed of the sampling.

    Returns:
        The drawing as SVG, the practice judge's verdict, the outline as JSON and the model's reply.
    """
    try:
        return displayed(task, on_card(task, int(seed)))
    except ZeroGPUQuotaExceeded:  # the visitor's calls for the day are used up
        told = (f"**Hugging Face has no more card time for you today.** Visitors who are signed in at "
                f"[huggingface.co]({SPACE}) get more. Or press **Ask on the processor**: the same model and "
                "the same practice judge on the Space's processor, about two minutes per answer.")
        return drawing(task, None), told, "", ""


def ask_on_processor(task: Task, seed: float) -> tuple[str, str, str, str]:
    """Ask the taught designer for one outline on the Space's processor, which takes about two minutes and needs
    no card time.

    Args:
        task: The task whose paper the model reads.
        seed: The seed of the sampling.

    Returns:
        The drawing as SVG, the practice judge's verdict, the outline as JSON and the model's reply.
    """
    return displayed(task, on_processor(task, int(seed)))


with gr.Blocks(title="Tunnel-Taught: ask the taught designer") as demo:
    gr.Markdown(
        "# Ask the taught designer\n"
        "LFM3-1.7B, a small open language model, taught by a wind tunnel alone: first on the best shapes an "
        "optimiser found, then by reinforcement with the tunnel's drag as the only reward. Pick a task, read "
        "the paper the model reads, and ask it for a fairing around the cargo. It answers once here; in the "
        "exam it has eight practice runs with feedback before its best shape is scored.\n\n"
        "The model learned on tasks drawn like these, never on the tasks drawn with the exam's seed, and seven "
        "of its training tasks are the exam's own tunnel at a lower Reynolds number.\n\n"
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
        seed = gr.Number(value=0, precision=0, minimum=0, label="Seed")
    shown = gr.Textbox(paper, label="The paper the model reads", lines=12, interactive=False)
    with gr.Row():
        button = gr.Button("Ask for an outline", variant="primary")
        slow = gr.Button("Ask on the processor (about two minutes, no card)")
    picture = gr.HTML(shown_picture)
    told = gr.Markdown(shown_told)
    outline = gr.Textbox(shown_outline, label="The outline, as JSON", buttons=["copy"], interactive=False)
    gr.Markdown(f"For the official score of an outline for task 0, paste it at the [official desk]({DESK}).")
    reply = gr.Textbox(shown_reply, label="The model's reply, as it wrote it", lines=4, interactive=False)

    choice.change(chosen, choice, [task, shown, picture, told, outline, reply])
    # One call at a time: two workers that compile the tunnel's kernel at once would share one cache folder.
    button.click(ask, [task, seed], [picture, told, outline, reply], api_name="ask", concurrency_limit=1)
    # The processor's process answers one question at a time.
    slow.click(ask_on_processor, [task, seed], [picture, told, outline, reply], api_name="ask_on_processor",
               concurrency_limit=1)

if __name__ == "__main__":
    demo.launch()
