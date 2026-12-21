# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The official desk: one outline in, the official judge's answer out.

Runs as a Hugging Face Space on ZeroGPU. The web process there has no graphics card. A card is lent for
one call at a time, to a worker process forked from the web process, and only inside a function marked
`spaces.GPU`. So warp is imported there and nowhere else: a CUDA context made in the web process would not
survive the fork."""
import json
import time

import gradio as gr
import spaces

from tunnel_taught import geometry
from tunnel_taught.tasks import Task

TASK = Task()


@spaces.GPU(duration=60)
def measure(outline: geometry.Polygon | None) -> dict:
    """The official judge, on the card that is lent for this call."""
    start = time.perf_counter()
    import warp as wp

    from tunnel_taught import judge

    result = judge.official(TASK, [outline], device="cuda")[0]
    return {**result, "judge": judge.VERSION, "card": wp.get_device("cuda").name,
            "seconds": round(time.perf_counter() - start, 1)}


def score(outline: str) -> dict:
    """Official drag of one outline around the cargo of the first task.

    Args:
        outline: The corners of a closed polygon as JSON, [[x, y], [x, y], ...]. Empty for the bare cargo.

    Returns:
        The answer of the official judge: the mean drag over four grid positions, the spread and the four
        drags, or a refusal with its reason.
    """
    points = None
    if outline.strip():
        try:
            points = json.loads(outline)
        except (ValueError, RecursionError):  # not JSON, a number of thousands of digits, or nested too deep
            return {"ok": False, "error": "the outline is not JSON"}
        # The rule check of the exam, before any card is asked for: a refused outline costs no card time.
        error = geometry.check(TASK, points)
        if error:
            return {"ok": False, "error": error}
    return measure(points)


demo = gr.Interface(
    fn=score,
    inputs=gr.Textbox(label="Outline", placeholder="[[x, y], [x, y], ...]   empty: the bare cargo", lines=4),
    outputs=gr.JSON(label="Official judge"),
    title="Tunnel-Taught: the official desk",
    api_name="score",
    flagging_mode="never",
    # One call at a time: two workers that compile the tunnel's kernel at once would share one cache folder.
    concurrency_limit=1,
)

if __name__ == "__main__":
    demo.launch()
