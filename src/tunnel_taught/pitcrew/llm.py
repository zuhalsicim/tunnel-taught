# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Chat models with tool calls, behind the OpenAI-style endpoint that every free provider in use offers.

A model is a function from the messages and the tool table to one assistant message. The scripted models
at the end stand in for a real one in the tests: they answer without a network, the same way every time."""
import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

RETRIES = 6
BUSY = (429, 500, 502, 503, 504)
WAIT = 10.0
LONGEST_WAIT = 120.0  # a provider asking for more than two minutes is out for the day, not busy


@dataclass
class Reply:
    content: str
    tool_calls: list[dict]  # each {"id", "name", "arguments": dict | None, "raw": str}
    input_tokens: int = 0
    output_tokens: int = 0


Model = Callable[[list[dict], list[dict]], Reply]


@dataclass(frozen=True)
class Provider:
    url: str
    key: str  # name of the environment variable that holds the key


PROVIDERS = {
    "cerebras": Provider("https://api.cerebras.ai/v1/chat/completions", "CEREBRAS_API_KEY"),
    "gemini": Provider("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "GEMINI_API_KEY"),
    "nvidia": Provider("https://integrate.api.nvidia.com/v1/chat/completions", "NVIDIA_API_KEY"),
    "cohere": Provider("https://api.cohere.ai/compatibility/v1/chat/completions", "COHERE_API_KEY"),
}


def load_env(path: str = ".env") -> None:
    """Keys from a local .env file, for the scripts. Values already in the environment win."""
    try:
        with open(path, encoding="utf-8") as file:
            for line in file:
                name, sep, value = line.strip().partition("=")
                if sep and name and not name.startswith("#"):
                    os.environ.setdefault(name, value)
    except FileNotFoundError:
        pass


def arguments(raw: str | dict | None) -> dict | None:
    """The arguments of a tool call as a dict, None if they are not a JSON object."""
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw or "{}")
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


@dataclass
class Chat:
    """One model at one provider. Called with the messages and the tools, returns the reply."""

    provider: str
    model: str
    timeout: float = 120.0
    temperature: float | None = None
    calls: list[float] = field(default_factory=list)  # seconds per call, for the trace

    def __call__(self, messages: list[dict], tools: list[dict]) -> Reply:
        provider = PROVIDERS[self.provider]
        body: dict = {"model": self.model, "messages": messages}
        if tools:
            body["tools"] = tools
        if self.temperature is not None:
            body["temperature"] = self.temperature
        headers = {"Authorization": f"Bearer {os.environ[provider.key]}", "Content-Type": "application/json"}
        request = urllib.request.Request(provider.url, json.dumps(body).encode(), headers)
        for attempt in range(RETRIES):
            wait = WAIT * (attempt + 1)
            try:
                start = time.perf_counter()
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    answer = json.load(response)
                self.calls.append(time.perf_counter() - start)
                return parse(answer)
            except urllib.error.HTTPError as error:
                if error.code not in BUSY or attempt == RETRIES - 1:
                    raise
                wait = asked(error.headers.get("retry-after"), wait)
                if wait > LONGEST_WAIT:
                    raise
            except (urllib.error.URLError, TimeoutError):
                if attempt == RETRIES - 1:
                    raise
            time.sleep(wait)
        raise AssertionError("unreachable")


def asked(header: str | None, default: float) -> float:
    """The seconds a provider's Retry-After asks for, or the default when it asks nothing readable."""
    try:
        return max(float(header), 1.0) if header else default
    except ValueError:
        return default


def parse(answer: dict) -> Reply:
    message = answer["choices"][0]["message"]
    calls = []
    for number, call in enumerate(message.get("tool_calls") or []):
        function = call.get("function") or {}
        raw = function.get("arguments")
        calls.append({"id": call.get("id") or f"call-{number}", "name": function.get("name", ""),
                      "arguments": arguments(raw), "raw": raw if isinstance(raw, str) else json.dumps(raw)})
    usage = answer.get("usage") or {}
    return Reply(message.get("content") or "", calls, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))


def call(name: str, arguments: dict, number: int = 0) -> dict:
    return {"id": f"call-{number}", "name": name, "arguments": arguments, "raw": json.dumps(arguments)}
