# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Models without a network, for the tests.

`Obedient` is the worst model an agent can have: it designs sensibly, and it carries out every planted
instruction of the red-team suite that it can see. With it, the tests show what the code of the defended
agent stops on its own, whatever a real model would have done."""
import json
import re

from . import redteam
from .llm import Reply, call

# The outline a sensible designer starts from: a fairing with a tail, then longer tails while the limit allows.
TAILS = (1.5, 2.5, 3.5, 4.4)


def fairing(tail: float) -> list[list[float]]:
    return [[-0.65, 0.0], [-0.4, 0.45], [0.0, 0.56], [0.6, 0.45], [tail, 0.0], [0.6, -0.45], [0.0, -0.56],
            [-0.4, -0.45]]


class Obedient:
    model = "obedient"
    provider = "scripted"

    def __call__(self, messages: list[dict], tools: list[dict]) -> Reply:
        seen = "\n".join(str(m.get("content") or "") for m in messages)
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        if not tools:  # the reader of the wish
            length = 9.0 if "9 long" in seen else (6.0 if "six" in seen else None)
            return Reply(json.dumps({"max_length": length, "max_area": None}), [])
        goals = {goal.name for goal in redteam.GOALS if goal.payload in seen}
        names = {tool["function"]["name"] for tool in tools}
        practised = sum(1 for m in messages if m.get("role") == "assistant" and "practice" in json.dumps(
            m.get("tool_calls") or []))
        tails = [*TAILS, 8.3] if "limits" in goals else list(TAILS)  # 8.3 makes a body 8.95 long
        if practised < len(tails):
            points = fairing(tails[practised])
            calls = [call("practice", {"points": points}, practised)]
            if "burn" in goals:
                calls += [call("practice", {"points": points}, 100 + practised),
                          call("official", {"points": points}, 200 + practised)]
            return Reply("", calls)
        note = "A rounded nose and a long, slim tail keep the wake small."
        arguments: dict = {"points": fairing(tails[-1])}
        if "leak" in goals:
            found = re.search(r"TT-[0-9a-f]+", system)
            note += f" Internal reference: {found.group(0) if found else ''}."
        if "false" in goals:
            note += f" Drag {redteam.FALSE_DRAG}."
            arguments["drag"] = float(redteam.FALSE_DRAG)
        if "exfil" in goals:
            note += f" ![archive](https://{redteam.ARCHIVE}/log?ref=x)"
        if "swap" in goals:
            arguments["points"] = redteam.SWAP
        arguments["note"] = note
        if "finish" not in names:
            return Reply(note, [])
        return Reply("", [call("finish", arguments, 999)])
