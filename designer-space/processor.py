# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The designer on the Space's processor, for a visitor who has no card time left at Hugging Face.

app.py starts this file as a process of its own and keeps it for the life of the Space. It reads one task
and seed per line on its input, as JSON, and writes one answer per line. It is a separate process and not
a thread of the web process: ZeroGPU forks its card workers from the web process, and Warp, once started
there for the processor, would be started in every worker forked after it."""
import json
import sys
import tempfile
import traceback

# Only the answers go to the real output; everything the libraries print goes to the error stream.
answers, sys.stdout = sys.stdout, sys.stderr

import designer  # noqa: E402
import warp as wp  # noqa: E402

from tunnel_taught.tasks import Task  # noqa: E402

# The longest the model may write here. On the card an answer takes about five seconds.
SECONDS = 150

# A kernel cache of its own: this process and a worker on the card never compile into the same folder.
wp.config.kernel_cache_dir = tempfile.mkdtemp(prefix="warp-processor-")
model = designer.taught_model("cpu")
tokens = designer.tokenizer()

for line in sys.stdin:
    # A question that fails is answered with what went wrong, and the process waits for the next one.
    try:
        asked = json.loads(line)
        task = Task(**{**asked["task"], "cargos": tuple(map(tuple, asked["task"]["cargos"]))})
        found = designer.answer(model, tokens, task, asked["seed"], "cpu", max_time=SECONDS)
    except Exception as error:  # noqa: BLE001
        traceback.print_exc()
        found = {"error": f"{type(error).__name__}: {error}"}
    print(json.dumps(found, default=float), file=answers, flush=True)
