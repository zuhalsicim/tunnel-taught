# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The agent's test set: wishes in words and the limits each one states.

A wish is solved when the agent reads its limits right, answers with an outline that keeps them, and that
outline's practice drag is below the bare cargo's (1.5513 on the practice judge). The set mixes plain
English, numbers in words and digits, German, a wish without limits and two that state both limits."""
from dataclasses import dataclass

BARE_PRACTICE = 1.5513  # the bare cargo on the practice judge (web/src/data/exam.json)


@dataclass(frozen=True)
class Wish:
    text: str
    max_length: float | None
    max_area: float | None


WISHES = (
    Wish("shorter than six, as little drag as you can", 6.0, None),
    Wish("as little drag as possible, no other limit", None, None),
    Wish("at most 3.5 long, please", 3.5, None),
    Wish("keep the body no longer than four cargo diameters", 4.0, None),
    Wish("the area must stay under 2, length is free", None, 2.0),
    Wish("length 5 at most and area at most 1.8", 5.0, 1.8),
    Wish("make it short: two and a half diameters, no more", 2.5, None),
    Wish("höchstens fünf lang, so wenig Widerstand wie möglich", 5.0, None),
    Wish("a compact fairing, length at most 3", 3.0, None),
    Wish("long and slim is fine up to 9, area no more than 3", 9.0, 3.0),
    Wish("nicht länger als 4,5 bitte", 4.5, None),
    Wish("lowest drag you can find under a length limit of seven", 7.0, None),
)
