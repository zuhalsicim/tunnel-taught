# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Ask the live page once for each fixed task, and keep what it showed, for the page to show before anybody
asks. A visitor whose daily card time at Hugging Face is used up still sees the model at work.

  uv run --no-project --with gradio_client python designer-space/record.py

The file is written only once every answer has come back from a card, so a failed call, or one the card
did not answer, leaves the old one in place.

A Hugging Face login (`hf auth login`) gives the calls more card time than an anonymous visitor has."""
import datetime
import json
from pathlib import Path

from gradio_client import Client
from huggingface_hub import get_token

SPACE = "ZuhalSicim/tunnel-taught-designer-demo"
SEED = 0
RECORDED = Path(__file__).parent / "recorded.json"

if __name__ == "__main__":
    client = Client(SPACE, token=get_token(), verbose=False)
    api = client.view_api(print_info=False, return_format="dict")
    # The tasks on offer, as the page lists them. The last is the random task, which has no fixed answer.
    choices = api["named_endpoints"]["/chosen"]["parameters"][0]["type"]["enum"][:-1]
    answers = {}
    for choice in choices:
        client.predict(choice, api_name="/chosen")  # the page keeps the chosen task for this session
        answers[choice] = client.predict(SEED, api_name="/ask")
        # Only an answer from a card is kept: one without a card points the visitor to the processor.
        if "on the card ZeroGPU lent" not in answers[choice][1]:
            raise SystemExit(f"{choice}: no card answered, so {RECORDED.name} is left as it was.")
    recorded = {"date": datetime.date.today().isoformat(), "seed": SEED, "answers": answers}
    RECORDED.write_text(json.dumps(recorded, indent=1) + "\n", encoding="utf-8")
