"""The drag floor of entry 29 in a Colab notebook with one card.

In a cell:

  !git clone -q https://github.com/zuhalsicim/tunnel-taught /content/tt
  %cd /content/tt
  !git checkout -q drag-floor
  %run kaggle/floor/colab.py

It runs floor.py with its files in /content/floor. Both descents share the one card. Once Drive is
mounted, the files are copied into My Drive/tunnel-taught-drag-floor every five minutes, so a recycled
runtime loses at most the last five minutes.
"""
import os
import runpy
import shutil
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path("/content/floor")
DRIVE = Path("/content/drive/MyDrive/tunnel-taught-drag-floor")
EVERY = 300


def mirror() -> bool:
    """Copy every file of the run into Drive; False while Drive is not mounted."""
    if not DRIVE.parent.is_dir():
        return False
    DRIVE.mkdir(exist_ok=True)
    for file in OUT.iterdir():
        shutil.copyfile(file, DRIVE / file.name)
    return True


def keep_mirroring(stop: threading.Event) -> None:
    while not stop.wait(EVERY):
        mirror()


OUT.mkdir(exist_ok=True)
os.chdir(OUT)
stop = threading.Event()
threading.Thread(target=keep_mirroring, args=(stop,), daemon=True).start()
try:
    runpy.run_path(str(HERE / "floor.py"), run_name="__main__")
finally:
    stop.set()
    print("copied to Drive" if mirror() else "Drive not mounted: the files are only in /content/floor", flush=True)
