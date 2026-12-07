"""Ask the live page once for each fixed task, and keep what it showed, for the page to show before anybody
asks. A visitor whose daily card time at Hugging Face is used up still sees the model at work.

  uv run --no-project --with gradio_client python designer-space/record.py

The file is written only once every answer has come back, so a failed call leaves the old one in place.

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
    recorded = {"date": datetime.date.today().isoformat(), "seed": SEED, "answers": answers}
    RECORDED.write_text(json.dumps(recorded, indent=1) + "\n", encoding="utf-8")
