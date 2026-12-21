# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Check an entry for the open board as the board's workflow does (DECISIONS.md, entry 34).

  python scripts/check_entry.py results/exam/my-model.jsonl
  gh api --paginate repos/OWNER/REPO/pulls/NUMBER/files --jq '.[] | [.status, .filename] | @tsv' |
      python scripts/check_entry.py --changes

Every attempt of the file is run again here from its replies alone, on a processor, and its best outline is
scored again at the official desk. The entry stands only if both find what the file says. A token in
HF_TOKEN gives the desk more card time than the allowance for visitors who are not signed in.

With --changes the script reads what a pull request changes and prints the one entry file it adds, or
turns the pull request away.

Exit status 0: the entry stands. 1: it is turned away, and the reason is printed. 2: the desk gave no
answer, which says nothing about the entry; check it again later.
"""
import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tunnel_taught import entry, exam  # noqa: E402
from tunnel_taught.tasks import Task  # noqa: E402

LARGEST_FILE = 8_000_000  # bytes; ten attempts of sixteen long replies stay far below


def read(path: Path) -> list:
    if path.stat().st_size > LARGEST_FILE:
        raise entry.Rejected(f"{path.name} is larger than {LARGEST_FILE:,} bytes")
    try:
        # Every line is an attempt, as the board reads the file: a blank line is no attempt, and the board
        # would fail on it.
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise entry.Rejected(f"{path.name} is not one JSON object per line: {error}") from None


def confirm(line: dict) -> dict:
    return entry.confirm(Task(), line)


def summary(name: str, lines: list[dict]) -> str:
    """The entry as a short Markdown table, for the pull request's page."""
    rows = [f"### {name}: the entry stands", "", "| Attempt | Practice runs | Best practice run | Official drag |",
            "|---|---|---|---|"]
    for line in lines:
        if "turns" not in line:
            rows.append(f"| {line['attempt']} | lost | | |")
            continue
        official = f"{line['drag']:.4f}" if line.get("ok") else f"no score: {line.get('error')}"
        practice = f"{line['practice_drag']:.4f}" if "practice_drag" in line else ""
        rows.append(f"| {line['attempt']} | {line['runs']} | {practice} | {official} |")
    return "\n".join(rows) + "\n"


def main(path: Path) -> None:
    name = path.name.removesuffix(".jsonl")
    lines = read(path)
    entry.rules(name, lines, datetime.now(UTC).date())
    whole = [line for line in lines if "turns" in line]
    print(f"{name}: {len(lines)} attempts, {len(whole)} to run again", file=sys.stderr, flush=True)
    # A practice run takes a minute or two on a processor, so the attempts are run again side by side.
    with ProcessPoolExecutor() as pool:
        again = list(pool.map(confirm, whole))
    measure = entry.desk(os.environ.get("HF_TOKEN") or None)
    for line, practised in zip(whole, again, strict=True):
        entry.compare(line, exam.score(Task(), practised, measure=measure))
        print(f"attempt {line['attempt']}: confirmed", file=sys.stderr, flush=True)
    text = summary(name, lines)
    print(text)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as page:
            page.write(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("entry", type=Path, nargs="?", help="the entry file, results/exam/<name>.jsonl")
    parser.add_argument("--changes", action="store_true",
                        help="read the files of a pull request, a status and a path per line, from standard input")
    args = parser.parse_args()
    try:
        if args.changes:
            print(entry.changes(sys.stdin.read()))
        elif args.entry:
            main(args.entry)
        else:
            parser.error("name an entry file, or give --changes")
    except entry.Rejected as reason:
        sys.exit(f"Turned away: {reason}")
    except entry.DeskError as error:
        print(f"Not checked: {error}", file=sys.stderr)
        sys.exit(2)
