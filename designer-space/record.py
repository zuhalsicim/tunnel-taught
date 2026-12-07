"""Ask the live page once for each fixed task, and keep what it showed, for the page to show before anybody
asks. A visitor whose daily card time at Hugging Face is used up still sees the model at work.

  uv run --no-project --with gradio_client python designer-space/record.py > designer-space/recorded.json

A Hugging Face login (`hf auth login`) gives the calls more card time than an anonymous visitor has."""
import datetime
import json

from gradio_client import Client
from huggingface_hub import get_token

SPACE = "ZuhalSicim/tunnel-taught-designer-demo"
SEED = 0

if __name__ == "__main__":
    client = Client(SPACE, token=get_token(), verbose=False)
    api = client.view_api(print_info=False, return_format="dict")
    # The tasks on offer, as the page lists them. The last is the random task, which has no fixed answer.
    choices = api["named_endpoints"]["/chosen"]["parameters"][0]["type"]["enum"][:-1]
    answers = {}
    for choice in choices:
        client.predict(choice, api_name="/chosen")  # the page keeps the chosen task for this session
        answers[choice] = client.predict(SEED, api_name="/ask")
    print(json.dumps({"date": datetime.date.today().isoformat(), "seed": SEED, "answers": answers}, indent=1))
