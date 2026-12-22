# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The exam board: one row per designer from the attempts in results/exam.

  python scripts/exam_board.py > results/exam_board.json      `npm --prefix web run board-data` does this and the rest
  python scripts/exam_board.py --table        the same board as the Markdown table of the README

An attempt that the endpoint broke off, before the first answer or in the middle, is no attempt. Those are
counted as lost.
An attempt that an earlier judge scored counts with what today's judge says about its outline: the line of
scripts/rescore_exam.py in results/exam_rescored.jsonl. Without such a line it stays off the board, and
the script says which attempts are waiting.
"minutes" is the median time of an attempt by the clock: the designer's thinking and the tunnel runs together.
Every row names the judge that scored it, the date of its attempts, who entered it and whether it is the
owner's own designer (DECISIONS.md, entry 34). For the rows that were there before the board was open these
come from results/exam_entries.json; an entry of the open board carries its date and entrant in its lines.
Whether a row is the owner's own comes from that file alone.
"Runs worse than bare" counts every run that finished in the sitting, not only the counted one, as today's
official judge measured it with scripts/runs_against_bare.py into results/exam_runs.jsonl: how many had more
drag than the cargo alone, out of those it scored. "Official against practice" is today's official drag of an
outline over today's practice drag of the same outline, minus one, as a median in per cent: first over the
outlines the designer kept, then over all its runs (DECISIONS.md, entry 51). A row whose runs were not measured
yet, such as a new entry of the open board, leaves both empty.
"""
import argparse
import json
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunnel_taught import exam, judge  # noqa: E402

OLD_SCORE = ("drag", "spread", "bare_drag")


def entered(name: str, records: list[dict], known: dict) -> dict:
    """When a row's attempts were sat, who entered it, and whether it is the owner's own designer."""
    if name in known:
        return {"date": known[name]["date"], "by": known[name]["by"], "own": known[name].get("own", False)}
    open_entry = [record["entry"] for record in records if "entry" in record]
    if not open_entry:
        sys.exit(f"{name}: neither in results/exam_entries.json nor an entry of the open board")
    return {"date": max(line["date"] for line in open_entry), "by": open_entry[0]["by"], "own": False}


def table(rows: list[dict]) -> str:
    """The board as Markdown. Drag columns are official scores; the two practice columns show how far the
    designer came within one attempt."""
    lines = ["| Designer | Attempts scored | Best | Median | Worst | Drag removed | First run to best run | "
             "Runs worse than bare | Official against practice, kept / all | Refused answers | Minutes |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for row in rows:
        counted = f"{row['scored']} of {row['attempts']}" + (f", {row['lost']} lost" if row["lost"] else "")
        worse, runs = row.get("worse_runs"), row.get("measured_runs")
        worse = f"{worse} of {runs}, {round(100 * worse / runs)} %" if runs else ""
        if not row["scored"]:
            cells = [row["designer"], counted, "", "", "", "", "", worse, "", "", ""]
            lines.append("|" + "|".join(f" {cell} " if cell else " " for cell in cells) + "|")
            continue
        gap = f"{100 * row['gap_kept']:.1f} / {100 * row['gap_all']:.1f} %" if "gap_kept" in row else ""
        lines.append(f"| {row['designer']} | {counted} | {row['best']:.3f} | {row['median']:.3f} | "
                     f"{row['worst']:.3f} | {round(100 * row['saved'])} % | {row['first_run']:.2f} to "
                     f"{row['best_run']:.2f} | {worse} | {gap} | {row['refused']:.1f} | {row['minutes']:.0f} |")
    return chr(10).join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--task", type=int, default=0, help="number of the task, as run_exam.py counts them")
    parser.add_argument("--table", action="store_true", help="print the Markdown table instead of JSON")
    args = parser.parse_args()
    again = {(line["designer"], line["task"], line["attempt"]): line for line in map(
        json.loads, (ROOT / "results/exam_rescored.jsonl").read_text(encoding="utf-8").splitlines())}
    known = json.loads((ROOT / "results/exam_entries.json").read_text(encoding="utf-8"))
    attempts, lost, entries = {}, {}, {}
    for file in sorted((ROOT / "results/exam").glob("*.jsonl")):
        records = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
        records = [record for record in records if record["task"] == args.task]
        for k, record in enumerate(records):
            if record.get("ok") and record.get("judge", 1) != judge.VERSION:
                measured = again.get((record["designer"], record["task"], record["attempt"]))
                if measured is None or measured["judge"] != judge.VERSION:
                    sys.exit(f"{file.stem}, attempt {record['attempt']}: not measured by judge {judge.VERSION} yet. "
                             "Run scripts/rescore_exam.py first.")
                # What the earlier judge said about the outline goes: a line without a score must not keep one.
                records[k] = {name: value for name, value in record.items() if name not in OLD_SCORE} | measured
        if records:
            attempts[file.stem] = [record for record in records if "turns" in record]
            lost[file.stem] = len(records) - len(attempts[file.stem])
            entries[file.stem] = entered(file.stem, records, known)
    rows = exam.board({name: records for name, records in attempts.items() if records})
    rows += [{"designer": name, "attempts": 0, "scored": 0} for name, records in attempts.items() if not records]
    minutes = {name: {"minutes": round(median(record["seconds"] for record in records) / 60, 1)} if records else {}
               for name, records in attempts.items()}
    rows = [row | minutes[row["designer"]] | {"lost": lost[row["designer"]], "judge": judge.VERSION}
            | entries[row["designer"]] for row in rows]
    measured, stale = {}, set()
    for line in map(json.loads, (ROOT / "results/exam_runs.jsonl").read_text(encoding="utf-8").splitlines()):
        if line["task"] != args.task:
            continue
        if line["judge"] == judge.VERSION:
            measured.setdefault(line["designer"], {})[line["attempt"], line["turn"]] = line
        else:
            stale.add(line["designer"])
    for row in rows:
        # Runs that only an earlier judge measured are no unmeasured row: their columns would vanish unnoticed.
        if row["designer"] in stale and row["designer"] not in measured:
            sys.exit(f"{row['designer']}: its runs were measured by an earlier judge, not by judge {judge.VERSION}. "
                     "Run scripts/runs_against_bare.py first.")
        try:
            row |= exam.against_bare(attempts[row["designer"]], measured.get(row["designer"], {}))
        except ValueError as error:
            sys.exit(f"{row['designer']}: {error} by judge {judge.VERSION}. Run scripts/runs_against_bare.py first.")
    if args.table:
        print(table(rows))
    else:
        # Six decimals, so that whoever rounds these again for a table gets the digit the full number gives.
        # With four, 1.184453 became 1.1845 and then 1.185.
        rows = [{key: round(value, 6) if isinstance(value, float) else value for key, value in row.items()}
                for row in rows]
        print(json.dumps({"task": args.task, "judge": judge.VERSION, "runs_per_attempt": exam.BUDGET,
                          "board": rows}, indent=1))
