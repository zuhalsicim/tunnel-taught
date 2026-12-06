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
from spaces.zero import ZeroGPUMiddleware  # noqa: E402

from tunnel_taught import api  # noqa: E402
from tunnel_taught.pitcrew import judges, llm  # noqa: E402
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
    """The judges on the lent card. The rule check runs first, here, so a refused outline costs no card."""

    def practice(self, task: Task, points: list) -> dict:
        return judges.refused(task, points) or practice_on_card(points)

    def official(self, task: Task, points: list) -> dict:
        return judges.refused(task, points) or official_on_card(points)


def unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


keep = api.Secrets(
    bytes.fromhex(os.environ["KEY_SECRET"]),
    bytes.fromhex(os.environ["FLAG_SECRET"]),
    Ed25519PrivateKey.from_private_bytes(unb64(os.environ["RECEIPT_KEY"])),
)
model = llm.Chat("cerebras", "gpt-oss-120b") if os.environ.get("CEREBRAS_API_KEY") else None
app = api.create(Card(), model, keep, trusted_hops=int(os.environ.get("TRUSTED_HOPS", "1")))

with gr.Blocks(title="Tunnel-Taught API") as page:  # not "demo": the Space would launch that one itself
    gr.Markdown("# Tunnel-Taught API\nThe API is under `/v1`, its documentation under [/docs](/docs). "
                "The rules and the challenge: [github.com/zuhalsicim/tunnel-taught](https://github.com/zuhalsicim/tunnel-taught).")

# The Space turns on server-side rendering, whose Node server takes port 7860 for itself when a page is mounted.
app = gr.mount_gradio_app(app, page, path="/", ssr_mode=False)
# A call that reaches a function marked spaces.GPU from a plain FastAPI route carries no visitor. This
# middleware hands ZeroGPU the visitor's token that Hugging Face's proxy adds to each request, so every
# visitor spends their own card time, as at the desk, and not an anonymous allowance that runs out at once.
app = ZeroGPUMiddleware(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860, proxy_headers=False)
