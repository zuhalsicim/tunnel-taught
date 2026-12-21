# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Retrieval over the repository's own writing: the decisions, the README and the docs.

Ranked with BM25 over words. The corpus is a few hundred passages of the project's own prose, and the
questions an agent asks are full of the same words ("tail", "grid", "drag"), so a word index finds them;
an embedding model would add a paid or rate-limited call and a result that is harder to explain. The
choice is entry 19 of DECISIONS.md."""
import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path

# The repository, or a copy of its notes and board where the package is installed without it (the Space).
ROOT = Path(os.environ.get("TUNNEL_TAUGHT_ROOT") or Path(__file__).resolve().parents[3])
SOURCES = ("DECISIONS.md", "README.md", "docs/how-the-tunnel-works.md")
# Passages are cut at headings and then at blank lines into pieces of about this many characters.
PASSAGE = 900
K1, B = 1.5, 0.75  # the usual BM25 constants
STOP = frozenset(re.findall(r"\w+", """
    a an and are as at be but by for from has have if in into is it its of on or so than that the then there these
    this to was were which with what when where who why how not no do does can"""))


@dataclass(frozen=True)
class Passage:
    source: str  # file and heading, e.g. "DECISIONS.md: 16. The second judge"
    text: str


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def blocks(text: str) -> list[tuple[str | None, str]]:
    """The paragraphs of a markdown file, each a heading (its title, no text) or text (None, the text). A
    heading is a `#` line outside a code fence, with or without a blank line after it; a fence stays in one
    block, blank lines and all."""
    found: list[tuple[str | None, str]] = []
    lines: list[str] = []
    fenced = False

    def close() -> None:
        if any(line.strip() for line in lines):
            found.append((None, "\n".join(lines)))
        lines.clear()

    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        title = None if fenced else re.match(r"#{1,6}\s+(.*)", line.strip())
        if title:
            close()
            found.append((title.group(1), ""))
        elif not fenced and not line.strip():
            close()
        else:
            lines.append(line)
    close()
    return found


def cut(source: str, text: str) -> list[Passage]:
    """A markdown file as passages, each under the heading it stands under."""
    passages, heading, piece = [], source, ""
    for title, block in blocks(text):
        if title is not None:
            if piece:
                passages.append(Passage(heading, piece.strip()))
            heading, piece = f"{source}: {title}", ""
            continue
        if len(piece) + len(block) > PASSAGE and piece:
            passages.append(Passage(heading, piece.strip()))
            piece = ""
        piece += block + "\n\n"
    if piece.strip():
        passages.append(Passage(heading, piece.strip()))
    return passages


@cache
def corpus() -> tuple[Passage, ...]:
    found: list[Passage] = []
    for name in SOURCES:
        path = ROOT / name
        if path.exists():
            found += cut(name, path.read_text(encoding="utf-8"))
    return tuple(found)


class Index:
    def __init__(self, passages: tuple[Passage, ...] | list[Passage]):
        self.passages = list(passages)
        self.bags = [Counter(words(p.source + " " + p.text)) for p in self.passages]
        self.lengths = [sum(bag.values()) for bag in self.bags]
        self.mean_length = sum(self.lengths) / max(1, len(self.lengths))
        df = Counter(word for bag in self.bags for word in bag)
        n = len(self.passages)
        self.idf = {word: math.log(1 + (n - count + 0.5) / (count + 0.5)) for word, count in df.items()}

    def search(self, query: str, k: int = 3) -> list[tuple[float, Passage]]:
        terms = words(query)
        scored = []
        for bag, length, passage in zip(self.bags, self.lengths, self.passages, strict=True):
            score = 0.0
            for term in terms:
                tf = bag.get(term, 0)
                if tf:
                    score += self.idf[term] * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / self.mean_length))
            if score > 0:
                scored.append((score, passage))
        scored.sort(key=lambda pair: -pair[0])
        return scored[:k]


@cache
def index() -> Index:
    return Index(corpus())
