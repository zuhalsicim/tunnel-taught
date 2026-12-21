# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Verify that every tracked source file begins with the required 2-line Apache-2.0 SPDX header."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXPECTED: dict[str, tuple[str, str]] = {
    ".py": ("# Copyright 2026 Zuhal Karadavut", "# SPDX-License-Identifier: Apache-2.0"),
    ".ts": ("// Copyright 2026 Zuhal Karadavut", "// SPDX-License-Identifier: Apache-2.0"),
    ".js": ("// Copyright 2026 Zuhal Karadavut", "// SPDX-License-Identifier: Apache-2.0"),
    ".mjs": ("// Copyright 2026 Zuhal Karadavut", "// SPDX-License-Identifier: Apache-2.0"),
    ".wgsl": ("// Copyright 2026 Zuhal Karadavut", "// SPDX-License-Identifier: Apache-2.0"),
    ".css": ("/* Copyright 2026 Zuhal Karadavut */", "/* SPDX-License-Identifier: Apache-2.0 */"),
}


def tracked_sources() -> list[Path]:
    proc = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    paths: list[Path] = []
    for rel in proc.stdout.splitlines():
        path = ROOT / rel
        if path.suffix in EXPECTED and path.is_file():
            paths.append(path)
    return sorted(paths)


def check_all() -> int:
    files = tracked_sources()
    failures: list[str] = []
    for path in files:
        raw = path.read_bytes()
        rel = path.relative_to(ROOT).as_posix()
        if b"\r\n" in raw:
            failures.append(f"{rel}: contains CRLF line endings")
        lines = raw.decode("utf-8").splitlines()
        want_first, want_second = EXPECTED[path.suffix]
        if len(lines) < 2 or lines[0] != want_first or lines[1] != want_second:
            failures.append(f"{rel}: missing or malformed 2-line SPDX header")
    if failures:
        for item in failures:
            print(f"SPDX check failed: {item}", file=sys.stderr)
        return 1
    print(f"Verified 2-line Apache-2.0 SPDX headers across {len(files)} source files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(check_all())
