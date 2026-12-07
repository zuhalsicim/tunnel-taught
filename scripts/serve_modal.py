"""Serve an open-weights model on one Modal card for one sitting, behind a key of the sitting's own.

  OPEN_WEIGHTS_KEY=<a key made for this sitting> modal run scripts/serve_modal.py

Some models have open weights and no free endpoint (DECISIONS.md, entry 28). vLLM serves them on a rented card
over its OpenAI-style chat endpoint, and a Modal tunnel makes that endpoint reachable from home. The exam then
runs at home as for every hosted model: scripts/run_exam.py sends the paper and the feedback through
`designers.chat_model`, and the practice and official runs stay on this machine's card. The tunnel's address is
printed to the log, and the app runs until it is stopped (`modal app stop tunnel-taught-open-weights`) or its
time is up.

The model, its revision and the image are fixed here, so that a row names what sat. vLLM reads the sampling
of the model's own generation config, as a provider serves its default.
"""
import os
import subprocess
import time
import urllib.request

import modal

MODEL = "Qwen/Qwen4-35B-A3B"
REVISION = "849378c8db0d4537b7c6731738147378729d8920"
# vLLM's image for this model, by digest: the tag moves.
IMAGE = "vllm/vllm-openai@sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286"
PORT = 8000
HOURS = 6

app = modal.App("tunnel-taught-open-weights")


# The weights take 73 GB on the card in bf16, more than an H100 holds, and the model's n-gram table 41 GB of host
# memory. No volume: the weights are downloaded again for each sitting and nothing stays behind.
# The key reaches vLLM in its environment (VLLM_API_KEY), where its log of the arguments does not show it.
@app.function(image=modal.Image.from_registry(IMAGE).entrypoint([]), gpu="H200", memory=96 * 1024,
              timeout=HOURS * 3600,
              secrets=[modal.Secret.from_dict({"VLLM_API_KEY": os.environ.get("OPEN_WEIGHTS_KEY", "")})])
def serve() -> None:
    server = subprocess.Popen(["vllm", "serve", MODEL, "--revision", REVISION, "--port", str(PORT),
                               "--trust-remote-code", "--max-model-len", "65536", "--reasoning-parser", "qwen4"])
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5):
                break
        except OSError:
            if server.poll() is not None:
                raise RuntimeError(f"vLLM ended with {server.returncode}") from None
            time.sleep(5)
    with modal.forward(PORT) as tunnel:
        print(f"endpoint {tunnel.url}", flush=True)
        server.wait()


@app.local_entrypoint()
def main() -> None:
    if not os.environ.get("OPEN_WEIGHTS_KEY"):
        raise SystemExit("OPEN_WEIGHTS_KEY is not set: the endpoint would be open to anyone with its address.")
    serve.remote()
