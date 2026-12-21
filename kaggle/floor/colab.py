# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The drag floor of entry 29 in a Colab notebook with one card.

In a cell:

  !git clone -q https://github.com/zuhalsicim/tunnel-taught /content/tt
  %cd /content/tt
  %run kaggle/floor/colab.py

Mount Drive first (the Files panel's button, then run the cell it adds): without it this refuses to
start, because a recycled runtime takes /content with it. It runs floor.py with its files in
/content/floor (emptied first), both descents sharing the one card, and copies them every five minutes
into a folder of their own, My Drive/tunnel-taught-drag-floor/<start time>, so a rerun never mixes its
files with an earlier run's. A copy goes to a temporary name and replaces the old one only when complete.
Each new step of a descent is also printed, so the notebook itself, which lives in Drive, keeps the
latest outline even if a copy fails.
"""
import os
import runpy
import shutil
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path("/content/floor")
DRIVE = Path("/content/drive/MyDrive/tunnel-taught-drag-floor") / time.strftime("%Y-%m-%d-%H%M")
EVERY = 300


printed: dict[str, int] = {}


def mirror() -> bool:
    """Copy every file of the run into Drive and print the descents' new steps; False without Drive."""
    for file in sorted(OUT.glob("descent_*.jsonl")):
        lines = file.read_text(encoding="utf-8").splitlines()
        for line in lines[printed.get(file.name, 0):]:
            print(file.name, line, flush=True)
        printed[file.name] = len(lines)
    if not DRIVE.parent.parent.is_dir():
        return False
    DRIVE.mkdir(parents=True, exist_ok=True)
    for file in OUT.iterdir():
        part = DRIVE / (file.name + ".part")
        shutil.copyfile(file, part)
        os.replace(part, DRIVE / file.name)  # the last complete copy stays until this one is whole
    return True


def keep_mirroring(stop: threading.Event) -> None:
    """Copy every five minutes; a failed copy is reported and the next one tried, so the thread lives on."""
    while not stop.wait(EVERY):
        try:
            mirror()
        except OSError as error:
            print(f"copy to Drive failed, trying again in {EVERY} s: {error}", flush=True)


if not DRIVE.parent.parent.is_dir():
    raise SystemExit("Mount Drive first: the Files panel's Drive button, then run the cell it adds.")
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir()
os.chdir(OUT)
stop = threading.Event()
copier = threading.Thread(target=keep_mirroring, args=(stop,), daemon=True)
copier.start()
try:
    runpy.run_path(str(HERE / "floor.py"), run_name="__main__")
finally:
    stop.set()
    copier.join()  # a copy already under way finishes before the last one starts
    print("copied to Drive" if mirror() else "Drive not mounted: the files are only in /content/floor", flush=True)
