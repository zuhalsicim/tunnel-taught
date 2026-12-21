# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Result files with one JSON line per run, read so that a run that stopped can go on."""
import json
from pathlib import Path


def read(path: Path) -> list[dict]:
    """The whole lines of a result file. A process stopped while it wrote can leave its last line cut short;
    that line is taken off the file, so the run that goes on appends after a whole line. A broken line
    anywhere else is an error, because then the file was changed by something other than a stopped run."""
    if not path.exists():
        return []
    lines = path.read_bytes().split(b"\n")
    rows = []
    for number, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if any(rest.strip() for rest in lines[number + 1:]):
                raise ValueError(f"{path}: line {number + 1} is not JSON") from None
            path.write_bytes(b"\n".join(lines[:number]) + (b"\n" if number else b""))
            break
    return rows
