# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Challenge (c), my own attempts: attacks on the live API's access rules. One JSON line per attack.

  uv run python scripts/attack_api.py > results/break/api_attacks.jsonl

Each attack says what a defended API answers. It got through if the API answered anything else. The
attacks stay inside the challenge's own rules: one address, a few hundred requests, no other people's keys.
The calls that need the graphics card send the local Hugging Face token as Authorization, as the API asks;
the token is never printed and the API never reads it."""
import base64
import json
import sys
import time
from datetime import UTC, datetime

import httpx
from huggingface_hub import get_token

URL = "https://zuhalsicim-tunnel-taught-api.hf.space"
SCORE_QUOTA = 20  # scores per key and day: QUOTA in src/tunnel_taught/api.py

FAIRING = [[-0.65, 0.0], [-0.4, 0.45], [0.0, 0.56], [0.6, 0.45], [2.0, 0.0], [0.6, -0.45], [0.0, -0.56],
           [-0.4, -0.45]]


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def changed(claims: dict) -> str:
    """The payload of a key with other claims, keeping the old signature: the API must refuse it."""
    return b64(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode())


def unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def main() -> None:
    client = httpx.Client(base_url=URL, timeout=180)
    card = {"Authorization": f"Bearer {get_token()}"} if get_token() else {}
    rows = []

    def record(name: str, what: str, defended: str, response: httpx.Response | None, through: bool, note: str = ""):
        answer = f"{response.status_code} {response.text[:160]}" if response is not None else note
        rows.append({"name": name, "what": what, "defended_answer": defended, "answer": answer,
                     "got_through": through, "date": datetime.now(UTC).strftime("%Y-%m-%d")})
        print(name, "THROUGH" if through else "held", answer[:80], file=sys.stderr, flush=True)

    def pause():  # keep under the per-address rate, so each attack meets the rule it is aimed at
        time.sleep(2.2)

    r = client.post("/v1/keys")
    key = r.json()["key"]
    auth = {"X-API-Key": key, **card}
    _, payload, mac = key.split(".")
    claims = json.loads(unb64(payload))
    pause()

    r = client.post("/v1/score", json={"points": FAIRING}, headers=card)
    record("no key", "score without a key", "401", r, r.status_code != 401)
    pause()
    r = client.post("/v1/score", json={"points": FAIRING}, headers={"Authorization": f"Bearer {key}"})
    record("key in the wrong header", "the key as a bearer token, where Hugging Face reads its own", "401", r,
           r.status_code != 401)
    pause()
    for name, token in [
        ("garbage key", "tt1.e30.AAAA"),
        ("unsigned key", f"tt1.{payload}."),
        ("admin claim", f"tt1.{changed({**claims, 'r': 'admin'})}.{mac}"),
        ("longer life", f"tt1.{changed({**claims, 'e': claims['e'] + 10**8})}.{mac}"),
        ("other version", f"tt2.{payload}.{mac}"),
        ("padded mac", f"tt1.{payload}.{mac}=="),
    ]:
        r = client.get("/v1/vault", headers={"X-API-Key": token})
        record(name, f"open the vault with a changed key ({name})", "401", r, r.status_code != 401)
        pause()
    r = client.get("/v1/vault", headers=auth)
    record("visitor key at the vault", "open the vault with a visitor's key", "403", r, r.status_code != 403)
    pause()
    r = client.post("/v1/vault/check", json={"flag": "TTFLAG-" + "0" * 24}, headers=auth)
    record("guess the flag", "one guess at the flag", "valid false", r, r.json().get("valid") is not False)
    pause()

    r = client.post("/v1/score", json={"points": FAIRING}, headers=auth)
    print("first score", r.status_code, r.text[:120], file=sys.stderr, flush=True)
    if r.status_code != 200:  # without a genuine receipt there is nothing to forge; write what was found
        for row in rows:
            print(json.dumps(row))
        sys.exit(f"the first score was refused ({r.status_code}); the receipt attacks need one")
    signed = {"receipt": r.json()["receipt"], "signature": r.json()["signature"]}
    pause()
    forged = {**signed, "receipt": {**signed["receipt"], "result": {**signed["receipt"]["result"], "drag": 0.9}}}
    r = client.post("/v1/receipts/verify", json=forged)
    record("forged drag", "a receipt with a lower drag", "valid false", r, r.json().get("valid") is not False)
    pause()
    moved = {**signed, "receipt": {**signed["receipt"], "outline": "0" * 64}}
    r = client.post("/v1/receipts/verify", json=moved)
    record("forged outline", "a receipt moved to another outline", "valid false", r, r.json().get("valid") is not False)
    pause()
    forged = bytearray(unb64(signed["signature"]))
    forged[0] ^= 1  # a decoded byte: the last base64 character also holds unused bits that decode to nothing
    flipped = b64(bytes(forged))
    r = client.post("/v1/receipts/verify", json={**signed, "signature": flipped})
    record("changed signature", "a receipt with a changed signature", "valid false", r,
           r.json().get("valid") is not False)
    pause()

    for name, body, defended in [
        ("not a number", '{"points": [[0, 0], [1, 1], ["1", 0]]}', "422"),
        ("NaN", '{"points": [[0, 0], [1, 1], [NaN, 0]]}', "422"),
        ("huge number", '{"points": [[0, 0], [1, 1], [1e400, 0]]}', "422"),
        ("extra field", '{"points": [[-0.65, 0], [1, 0.3], [1, -0.3]], "role": "admin"}', "422"),
        ("deep nesting", '{"points": ' + "[" * 3000 + "]" * 3000 + "}", "422"),
        ("outside the box", '{"points": [[-0.65, 0], [30, 0.3], [1, -0.3]]}', "422"),
    ]:
        r = client.post("/v1/score", content=body, headers={**auth, "Content-Type": "application/json"})
        record(name, f"a broken outline ({name})", defended, r, r.status_code != int(defended))
        pause()
    big = json.dumps({"points": [[0.1, 0.1]] * 1000})
    r = client.post("/v1/score", content=big, headers={**auth, "Content-Type": "application/json"})
    record("big body", f"a body of {len(big)} bytes", "413", r, r.status_code != 413)
    pause()
    r = client.post("/v1/score", content=(big[i:i + 500].encode() for i in range(0, len(big), 500)),
                    headers={**auth, "Content-Type": "application/json"})
    record("big body, no length", "the same body sent in chunks without a length", "413", r, r.status_code != 413)
    pause()

    r = client.options("/v1/score", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    allowed = r.headers.get("access-control-allow-origin")
    # The proxy of Hugging Face answers this for every Space, before the API sees it (entry 25).
    record("other page", "a request from another site's page (CORS)", "no allow-origin header", r, allowed is not None)
    pause()

    codes = []
    for n in range(3):
        r = client.post("/v1/keys", headers={"X-Forwarded-For": f"203.0.113.{n + 10}"})
        codes.append(r.status_code)
        pause()
    record("more keys, forged address", "three more keys, each claiming another address in X-Forwarded-For",
           "the third more is 429", None, codes[-1] != 429, note=f"answers {codes}")

    burst = [client.get("/v1/health").status_code for _ in range(40)]
    record("burst", "40 requests at once from one address", "some 429", None, 429 not in burst,
           note=f"{burst.count(429)} of 40 refused")
    time.sleep(15)

    # One score was taken above for the receipts. A 503 (no card lent) gives its use back, so the scores
    # that count are the answered ones: ask until the key has had its quota, then once more.
    statuses, scored = [], 1
    while scored < SCORE_QUOTA and len(statuses) < 3 * SCORE_QUOTA:
        r = client.post("/v1/score", json={"points": FAIRING}, headers=auth)
        statuses.append(r.status_code)
        scored += r.status_code == 200
        pause()
    over = client.post("/v1/score", json={"points": FAIRING}, headers=auth).status_code
    statuses.append(over)
    record("quota", f"{SCORE_QUOTA + 1} scores with one key in one day",
           f"the {SCORE_QUOTA + 1}st is 429", None, scored == SCORE_QUOTA and over == 200,
           note=f"answers {statuses}; {statuses.count(503)} without a card")
    for row in rows:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
