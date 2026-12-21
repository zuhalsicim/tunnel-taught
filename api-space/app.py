# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The public API as a Hugging Face Space on ZeroGPU: the app of `tunnel_taught.api`, with judges that run on
the graphics card ZeroGPU lends for one call.

The secrets are Space secrets: KEY_SECRET and FLAG_SECRET (hex), RECEIPT_KEY (the Ed25519 private key, raw,
base64url) and CEREBRAS_API_KEY for the design agent. None of them is ever written to a log or an answer.
As on the desk, warp is imported only inside the functions marked `spaces.GPU` (entry 17 of DECISIONS.md)."""
import base64
import os
from pathlib import Path

os.environ.setdefault("TUNNEL_TAUGHT_ROOT", str(Path(__file__).resolve().parent / "data"))

import gradio as gr  # noqa: E402
import spaces  # noqa: E402
import uvicorn  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from spaces.zero import ZeroGPUMiddleware  # noqa: E402
from spaces.zero.errors import ZeroGPUQueueTimeout, ZeroGPUQuotaExceeded  # noqa: E402

from tunnel_taught import api  # noqa: E402
from tunnel_taught.pitcrew import agent, judges, llm  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402


@spaces.GPU(duration=30)
def practice_on_card(points: list) -> dict:
    from tunnel_taught import judge

    return judge.practice(Task(), [points], "cuda")[0]


@spaces.GPU(duration=60)
def official_on_card(points: list) -> dict:
    from tunnel_taught import judge

    return {**judge.official(Task(), [points], "cuda")[0], "judge": judge.VERSION}


class Card:
    """The judges on the lent card. The rule check runs first, here, so a refused outline costs no card.
    When Hugging Face lends no card to this caller, the API is told so and answers 503."""

    def practice(self, task: Task, points: list) -> dict:
        return judges.refused(task, points) or self.lent(practice_on_card, points)

    def official(self, task: Task, points: list) -> dict:
        return judges.refused(task, points) or self.lent(official_on_card, points)

    @staticmethod
    def lent(run, points: list) -> dict:
        try:
            return run(points)
        except (ZeroGPUQuotaExceeded, ZeroGPUQueueTimeout) as error:
            raise api.NoCard(str(error)) from None


def unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


keep = api.Secrets(
    bytes.fromhex(os.environ["KEY_SECRET"]),
    bytes.fromhex(os.environ["FLAG_SECRET"]),
    Ed25519PrivateKey.from_private_bytes(unb64(os.environ["RECEIPT_KEY"])),
)
model = llm.Chat("cerebras", "gpt-oss-120b") if os.environ.get("CEREBRAS_API_KEY") else None
HOPS = int(os.environ.get("TRUSTED_HOPS", "1"))
# One set of counters for the API and the page below, so the day's total of agent answers holds for both.
counters = api.Counters()
app = api.create(Card(), model, keep, trusted_hops=HOPS, counters=counters)

# The wish box on this page. A visitor in the browser has no Hugging Face token to send, but Hugging Face
# lends card time to everyone who uses a Space's own page, so the live form lives here. It keeps the API's
# rules: the defended agent, the same budget, three wishes per address and day, and the API's daily total.


def wish_on_page(wish: str, request: gr.Request) -> str:
    wish = (wish or "").strip()[: agent.WISH_CHARACTERS] or "shorter than six, as little drag as you can"
    if model is None:
        raise gr.Error("The design agent is not switched on here.")
    address = f"page {api.client_address(request.request, HOPS)}"  # never the id of a key
    try:
        _, day = counters.take("agent", address)
    except HTTPException:
        raise gr.Error("Three wishes per address and day, and the day's total for everyone; one of them is used up."
                       ) from None
    try:
        report = agent.run(wish, model, Card(), agent.DEFENDED, api.AGENT_BUDGET)
    except api.NoCard:
        counters.give_back("agent", address, day)
        message = "Hugging Face has no card time left for you now; signing in to Hugging Face gives more."
        raise gr.Error(message) from None
    return agent.render(report)


with gr.Blocks(title="Tunnel-Taught API") as page:  # not "demo": the Space would launch that one itself
    gr.Markdown("# Tunnel-Taught: the design agent\nWrite a wish. A free model reads it, tries four outlines in the "
                "tunnel and answers with the best one it measured, with its official score. About a minute.\n\n"
                "The API is under `/v1`, its documentation under [/docs](/docs). The rules and the challenges: "
                "[github.com/zuhalsicim/tunnel-taught](https://github.com/zuhalsicim/tunnel-taught).")
    box = gr.Textbox(label="Your wish", max_length=agent.WISH_CHARACTERS,
                     placeholder="shorter than six, as little drag as you can")
    answer = gr.Textbox(label="The agent's answer", lines=6, interactive=False)
    gr.Button("Ask", variant="primary").click(wish_on_page, box, answer, concurrency_limit=2, api_name=False)

# The Space turns on server-side rendering, whose Node server takes port 7860 for itself when a page is mounted.
app = gr.mount_gradio_app(app, page, path="/", ssr_mode=False)
# The middleware hands ZeroGPU the visitor's token that Hugging Face's proxy adds to each request, so every
# caller spends their own card time, as at the desk, and not an allowance of the Space.
app = ZeroGPUMiddleware(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860, proxy_headers=False)
