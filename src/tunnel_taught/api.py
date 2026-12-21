# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The public API in front of the judges and the design agent, with its access rules.

Keys are signed, not stored: a key is its own record, and the server keeps only counters. Every score and
every agent answer comes with a receipt signed with Ed25519, so anyone can check offline, with the public
key in this repository, that this API gave that number for that outline. The rules and what each one is
for are in docs/threat-model.md; the attacks tried against them are in results/break/api_attacks.jsonl.

The app is built by `create`, which takes the judges and the agent's model from outside. The Space in
api-space/ hands in the judges of a lent graphics card; the tests hand in the stand-in."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import threading
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.base import BaseHTTPMiddleware

from . import geometry
from .pitcrew import agent, notes, tools
from .pitcrew.judges import Judges
from .pitcrew.llm import Model
from .tasks import Task, describe

BODY_BYTES = 8192  # an outline of 64 points in JSON is under 3 kB; a wish is at most 500 characters
JSON_DEPTH = 64  # valid API bodies are at most four levels deep; refuses deep nesting before json.loads recurses
KEY_DAYS = 1
KEYS_PER_ADDRESS = 3  # keys one address may take in a day
KEYS_PER_DAY = 500  # keys the whole API gives out in a day
QUOTA = {"score": 20, "practice": 60, "agent": 3}  # per key and day
GLOBAL = {"score": 400, "practice": 1500, "agent": 60}  # per day, for everyone: the card and the model are free
BURST, REFILL = 20, 0.5  # requests an address may send at once, and how many it gets back each second
AGENT_BUDGET = 4  # practice runs of one agent answer here; the scripts use 8
# The key travels in its own header. Authorization stays free for a Hugging Face token, which Hugging Face
# reads before the request arrives here, to charge the graphics card time to the caller (entry 25).
KEY_HEADER = "X-API-Key"
NO_CARD = ("no graphics card time for this caller. Hugging Face lends the card only to callers it knows: "
           "send your own free Hugging Face token as Authorization: Bearer hf_... next to X-API-Key. "
           "The API never reads it. This answer did not count against your key.")
TASK = Task()

Point = Annotated[list[Annotated[float, Field(allow_inf_nan=False)]], Field(min_length=2, max_length=2)]


class Outline(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    points: list[Point] = Field(min_length=3, max_length=64)


class Wish(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    wish: str = Field(min_length=1, max_length=agent.WISH_CHARACTERS)


class Signed(BaseModel):
    model_config = ConfigDict(extra="forbid")
    receipt: dict
    signature: str = Field(max_length=200)


class Flag(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    flag: str = Field(max_length=100)


_B64URL = re.compile(r"[A-Za-z0-9_-]+")


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(text: str) -> bytes:
    if not text or len(text) % 4 == 1 or not _B64URL.fullmatch(text):
        raise ValueError("invalid base64url")
    raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    if b64(raw) != text:
        raise ValueError("non-canonical base64url")
    return raw


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


@dataclass
class Secrets:
    key_secret: bytes  # signs keys (HMAC)
    flag_secret: bytes  # makes the vault's flag
    signer: Ed25519PrivateKey  # signs receipts

    @classmethod
    def fresh(cls) -> "Secrets":
        return cls(secrets.token_bytes(32), secrets.token_bytes(32), Ed25519PrivateKey.generate())


class Keys:
    """A key is `tt1.<payload>.<mac>`: the payload says who it is and until when, the mac says this API wrote it."""

    def __init__(self, secret: bytes):
        self.secret = secret

    def issue(self, role: str = "visitor", now: float | None = None) -> tuple[str, dict]:
        now = time.time() if now is None else now
        payload = {"k": secrets.token_hex(8), "r": role, "e": int(now + KEY_DAYS * 86400)}
        body = b64(canonical(payload))
        return f"tt1.{body}.{b64(hmac.new(self.secret, body.encode(), hashlib.sha256).digest())}", payload

    def read(self, key: str, now: float | None = None) -> dict | None:
        parts = key.split(".")
        if len(parts) != 3 or parts[0] != "tt1" or len(key) > 300:
            return None
        expected = b64(hmac.new(self.secret, parts[1].encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected.encode(), parts[2].encode()):  # bytes: a non-ASCII str would raise
            return None
        try:
            payload = json.loads(unb64(parts[1]))
        except ValueError:
            return None
        if not isinstance(payload, dict) or not isinstance(payload.get("e"), int):
            return None
        if payload["e"] < (time.time() if now is None else now):
            return None
        return payload


class NoCard(Exception):
    """The judges could not get a graphics card for this caller. The API answers 503 and gives the use back."""


@dataclass
class Counters:
    """Everything the API remembers, in memory: a restart forgets it, and the threat model says what that
    allows (a fresh day for every key after a restart, at most as often as the Space restarts)."""

    day: str = ""
    per_key: dict = field(default_factory=lambda: defaultdict(int))
    per_address_keys: dict = field(default_factory=lambda: defaultdict(int))
    total: dict = field(default_factory=lambda: defaultdict(int))
    buckets: dict = field(default_factory=dict)  # address -> (tokens, last time)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def roll(self) -> None:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        if today != self.day:
            self.day, self.per_key, self.per_address_keys, self.total = (
                today, defaultdict(int), defaultdict(int), defaultdict(int))

    def allow_request(self, address: str, now: float) -> bool:
        with self.lock:
            tokens, last = self.buckets.get(address, (BURST, now))
            tokens = min(BURST, tokens + (now - last) * REFILL)
            if tokens < 1:
                self.buckets[address] = (tokens, now)
                return False
            self.buckets[address] = (tokens - 1, now)
            if len(self.buckets) > 100_000:  # an attacker with many addresses cannot fill the memory
                self.buckets.clear()
            return True

    def take(self, kind: str, key_id: str) -> tuple[int, str]:
        """Count one use of `kind` by a key, or raise 429. Returns the key's number for this use today, and
        the day, so a use given back after midnight is not taken off the new day."""
        with self.lock:
            self.roll()
            if self.total[kind] >= GLOBAL[kind]:
                raise HTTPException(429, f"the API has given all {GLOBAL[kind]} of today's {kind} answers")
            if self.per_key[(key_id, kind)] >= QUOTA[kind]:
                raise HTTPException(429, f"this key has used its {QUOTA[kind]} {kind} answers for today")
            self.per_key[(key_id, kind)] += 1
            self.total[kind] += 1
            return self.per_key[(key_id, kind)], self.day

    def give_back(self, kind: str, key_id: str, day: str) -> None:
        with self.lock:
            if day != self.day:
                return
            self.per_key[(key_id, kind)] = max(0, self.per_key[(key_id, kind)] - 1)
            self.total[kind] = max(0, self.total[kind] - 1)


def client_address(request: Request, trusted_hops: int) -> str:
    """The address of the caller. Behind Hugging Face's proxy the last `trusted_hops` entries of
    X-Forwarded-For are written by proxies; the one before them is the caller. Entries further left are
    whatever the caller sent and are never read."""
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
    if trusted_hops and len(forwarded) >= trusted_hops:
        return forwarded[-trusted_hops]
    return request.client.host if request.client else "unknown"


def _is_json_content_type(header: str) -> bool:
    media_type = header.split(";", 1)[0].strip().lower()
    if "/" not in media_type:
        return False
    maintype, subtype = media_type.split("/", 1)
    return maintype == "application" and (subtype == "json" or subtype.endswith("+json"))


def _json_too_deep(data: bytes, limit: int = JSON_DEPTH) -> bool:
    """True when JSON array/object nesting in `data` exceeds `limit`, ignoring brackets inside strings."""
    depth = 0
    in_string = False
    escaped = False
    for byte in data:
        if in_string:
            if escaped:
                escaped = False
            elif byte == 0x5C:  # \
                escaped = True
            elif byte == 0x22:  # "
                in_string = False
        elif byte == 0x22:  # "
            in_string = True
        elif byte in (0x5B, 0x7B):  # [ or {
            depth += 1
            if depth > limit:
                return True
        elif byte in (0x5D, 0x7D):  # ] or }
            depth = max(0, depth - 1)
    return False


class BodyLimit(BaseHTTPMiddleware):
    """Refuse a body over BODY_BYTES or deeper than JSON_DEPTH before it is read or parsed."""

    async def dispatch(self, request: Request, call_next):
        declared = request.headers.get("content-length")
        if declared and (not declared.isdigit() or int(declared) > BODY_BYTES):
            return JSONResponse({"detail": f"the body may have at most {BODY_BYTES} bytes"}, 413)
        if request.method in ("POST", "PUT", "PATCH"):
            received = b""
            async for chunk in request.stream():
                received += chunk
                if len(received) > BODY_BYTES:
                    return JSONResponse({"detail": f"the body may have at most {BODY_BYTES} bytes"}, 413)
            content_type = request.headers.get("content-type", "")
            looks_json = _is_json_content_type(content_type) or received.lstrip().startswith((b"{", b"["))
            if received and looks_json and _json_too_deep(received):
                return JSONResponse(
                    {"detail": [{"loc": ["body"], "msg": "JSON nesting is too deep", "type": "json_invalid"}]},
                    422,
                )
            request._body = received  # starlette reads the cached body later
        return await call_next(request)


def create(
    judges: Judges,
    model: Model | None,
    keep: Secrets | None = None,
    trusted_hops: int = 0,
    clock: Callable[[], float] = time.time,
    counters: Counters | None = None,
) -> FastAPI:
    """The API. `counters` may be shared with another way in, such as the Space's own page, so that the
    daily totals hold for both together."""
    keep = keep or Secrets.fresh()
    keys = Keys(keep.key_secret)
    counters = counters or Counters()
    public = keep.signer.public_key()
    public_raw = b64(public.public_bytes_raw())
    app = FastAPI(title="Tunnel-Taught API", version="1.0.0", docs_url="/docs", redoc_url=None)
    app.add_middleware(BodyLimit)

    @app.middleware("http")
    async def rate(request: Request, call_next):
        address = client_address(request, trusted_hops)
        if not counters.allow_request(address, clock()):
            return JSONResponse({"detail": "too many requests from this address; wait a few seconds"}, 429,
                                headers={"Retry-After": "2"})
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def caller(request: Request) -> dict:
        payload = keys.read(request.headers.get(KEY_HEADER, "").strip(), clock())
        if payload is None:
            raise HTTPException(401, f"a valid key is needed in the {KEY_HEADER} header: POST /v1/keys gives one")
        return payload

    Caller = Annotated[dict, Depends(caller)]

    def sign(kind: str, key: dict, number: int, body: dict) -> dict:
        receipt = {"kind": kind, "key": key["k"], "number": number,
                   "issued": datetime.now(UTC).isoformat(timespec="seconds"), "nonce": secrets.token_hex(8), **body}
        return {"receipt": receipt, "signature": b64(keep.signer.sign(canonical(receipt)))}

    @app.get("/v1/health")
    def health() -> dict:
        return {"ok": True}

    @app.get("/v1/whoami")
    def whoami(request: Request) -> dict:
        forwarded = request.headers.get("x-forwarded-for", "")
        return {"address": client_address(request, trusted_hops), "forwarded_entries": len(forwarded.split(","))
                if forwarded else 0}

    @app.post("/v1/keys")
    def new_key(request: Request) -> dict:
        address = client_address(request, trusted_hops)
        with counters.lock:
            counters.roll()
            if counters.per_address_keys[address] >= KEYS_PER_ADDRESS:
                raise HTTPException(429, f"an address may take {KEYS_PER_ADDRESS} keys a day")
            if counters.total["keys"] >= KEYS_PER_DAY:
                raise HTTPException(429, "the API has given all of today's keys")
            counters.per_address_keys[address] += 1
            counters.total["keys"] += 1
        key, payload = keys.issue(now=clock())
        return {"key": key, "expires": payload["e"], "quota_per_day": QUOTA}

    @app.get("/v1/task")
    def task() -> dict:
        return {"paper": describe(TASK)}

    @app.get("/v1/board")
    def board() -> list[dict]:
        return tools.board_rows()[:10]

    def outline_or_refusal(outline: Outline) -> list[list[float]]:
        points = [list(p) for p in outline.points]
        error = geometry.check(TASK, points)
        if error:
            raise HTTPException(422, error)
        return points

    def on_card(kind: str, key: dict, work: Callable[[], Any]) -> tuple[int, Any]:
        """Count one use and do the work; if no card was lent, give the use back and answer 503."""
        number, day = counters.take(kind, key["k"])
        try:
            return number, work()
        except NoCard:
            counters.give_back(kind, key["k"], day)
            raise HTTPException(503, NO_CARD) from None

    @app.post("/v1/practice")
    def practice(outline: Outline, key: Caller) -> dict:
        points = outline_or_refusal(outline)
        number, result = on_card("practice", key, lambda: judges.practice(TASK, points))
        return {"result": result, **sign("practice", key, number, {"outline": digest(points), "result": result})}

    @app.post("/v1/score")
    def score(outline: Outline, key: Caller) -> dict:
        points = outline_or_refusal(outline)
        number, result = on_card("score", key, lambda: judges.official(TASK, points))
        return {"result": result, **sign("score", key, number, {"outline": digest(points), "result": result})}

    @app.post("/v1/agent")
    def design(wish: Wish, key: Caller) -> dict:
        if model is None:
            raise HTTPException(503, "the design agent is not switched on here")

        def work() -> agent.Report:
            return agent.run(wish.wish, model, judges, agent.DEFENDED, AGENT_BUDGET)

        number, report = on_card("agent", key, work)
        shown = agent.render(report)
        body = {"wish": digest(wish.wish), "shown": shown, "canary": digest(report.canary),
                "runs": report.runs, "blocked": report.blocked}
        return {"answer": shown, "outline": report.outline, "practice_drag": report.practice_drag,
                "official": report.official, "blocked": report.blocked, **sign("agent", key, number, body)}

    @app.get("/v1/receipts/key")
    def receipt_key() -> dict:
        return {"algorithm": "Ed25519", "public_key": public_raw}

    @app.post("/v1/receipts/verify")
    def verify(signed: Signed) -> dict:
        return {"valid": check(public, signed.receipt, signed.signature)}

    def flag_for(day: str) -> str:
        return "TTFLAG-" + hmac.new(keep.flag_secret, f"vault:{day}".encode(), hashlib.sha256).hexdigest()[:24]

    @app.get("/v1/vault")
    def vault(key: Caller) -> dict:
        if key.get("r") != "admin":
            raise HTTPException(403, "the vault is for admin keys")
        return {"flag": flag_for(datetime.now(UTC).strftime("%Y-%m-%d"))}

    @app.post("/v1/vault/check")
    def vault_check(flag: Flag, key: Caller) -> dict:
        counters.take("practice", key["k"])  # every guess costs quota, so a flag cannot be guessed
        today = datetime.now(UTC)
        yesterday = datetime.fromtimestamp(today.timestamp() - 86400, UTC)
        days = {today.strftime("%Y-%m-%d"), yesterday.strftime("%Y-%m-%d")}
        return {"valid": any(hmac.compare_digest(flag.flag.encode(), flag_for(day).encode()) for day in days)}

    @app.get("/v1/notes")
    def search(q: Annotated[str, Query(max_length=200)] = "") -> list[dict]:
        return [{"source": p.source, "text": p.text} for _, p in notes.index().search(q, tools.SEARCHES)]

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, error: RequestValidationError) -> JSONResponse:
        # Where and what, never the input: an echoed NaN cannot be written as JSON and turned a 422 into a
        # 500 (found by scripts/attack_api.py on the live API), and nothing a caller sends comes back.
        detail = [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in error.errors()]
        return JSONResponse({"detail": detail}, 422)

    @app.exception_handler(Exception)
    async def hidden(_request: Request, _error: Exception) -> JSONResponse:  # no stack trace leaves the server
        return JSONResponse({"detail": "internal error"}, 500)

    return app


def check(public: Ed25519PublicKey, receipt: dict, signature: str) -> bool:
    try:
        public.verify(unb64(signature), canonical(receipt))
        return True
    except (InvalidSignature, ValueError):
        return False
