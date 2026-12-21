# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Put the API Space on Hugging Face: the files of api-space/, the notes and the board it reads, and its secrets.

  uv run python scripts/deploy_api.py

The secrets are made once on this machine and kept in the git-ignored .env, so a new upload keeps every key
and receipt valid. They are sent to Hugging Face as Space secrets and printed nowhere. The public half of
the receipt key is written to api-space/receipt-key.txt, which belongs in the repository."""
import base64
import os
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from huggingface_hub import HfApi

from tunnel_taught.pitcrew import llm

ROOT = Path(__file__).resolve().parents[1]
SPACE = "ZuhalSicim/tunnel-taught-api"
DATA = ("DECISIONS.md", "README.md", "docs/how-the-tunnel-works.md", "web/src/data/exam.json")


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def made(name: str, make) -> str:
    """The secret from .env, or a new one that is added to .env."""
    if not os.environ.get(name):
        value = make()
        with (ROOT / ".env").open("a", encoding="utf-8") as env:
            env.write(f"\n{name}={value}")
        os.environ[name] = value
    return os.environ[name]


def main() -> None:
    llm.load_env(str(ROOT / ".env"))
    values = {
        "KEY_SECRET": made("KEY_SECRET", lambda: secrets.token_hex(32)),
        "FLAG_SECRET": made("FLAG_SECRET", lambda: secrets.token_hex(32)),
        "RECEIPT_KEY": made("RECEIPT_KEY", lambda: b64(Ed25519PrivateKey.generate().private_bytes_raw())),
        "CEREBRAS_API_KEY": os.environ["CEREBRAS_API_KEY"],
    }
    private = Ed25519PrivateKey.from_private_bytes(base64.urlsafe_b64decode(values["RECEIPT_KEY"] + "=="))
    (ROOT / "api-space" / "receipt-key.txt").write_text(b64(private.public_key().public_bytes_raw()) + "\n")
    hub = HfApi()
    hub.create_repo(SPACE, repo_type="space", space_sdk="gradio", exist_ok=True)
    hub.request_space_hardware(SPACE, "zero-a10g")  # ZeroGPU: free on the PRO plan, a card per call
    for name, value in values.items():
        hub.add_space_secret(SPACE, name, value)
    hub.upload_folder(repo_id=SPACE, repo_type="space", folder_path=str(ROOT / "api-space"),
                      commit_message="The API at the commit in requirements.txt")
    for name in DATA:
        hub.upload_file(path_or_fileobj=str(ROOT / name), path_in_repo=f"data/{name}", repo_id=SPACE,
                        repo_type="space", commit_message=f"data/{name}")
    print("uploaded; the Space builds now:", f"https://huggingface.co/spaces/{SPACE}")


if __name__ == "__main__":
    main()
