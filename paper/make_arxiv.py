# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The source bundle for arXiv: main.tex, numbers.tex, the bibliography as main.bbl, and Figure 1.

  uv run python paper/make_arxiv.py        writes paper/arxiv-source.tar.gz

Build the paper first (paper/README.md): main.bbl comes from that build. arXiv does not run BibTeX, so it
needs the .bbl and not refs.bib. If pdflatex is on the PATH, the bundle is unpacked into a temporary folder
and compiled there twice, so a missing file shows here and not on arXiv.
"""
import io
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

PAPER = Path(__file__).resolve().parent
FILES = (
    "main.tex",
    "numbers.tex",
    "main.bbl",
    "board.pdf",
    "fig_wake.png",
    "fig_judge_audit.pdf",
    "fig_outlines.pdf",
    "fig_pareto.pdf",
    "fig_rh_and_floor.pdf",
    "fig_their_shapes.png",
)
OUT = PAPER / "arxiv-source.tar.gz"


def bundle() -> None:
    missing = [name for name in FILES if not (PAPER / name).is_file()]
    if missing:
        raise SystemExit(f"missing {', '.join(missing)}: build the paper first (paper/README.md)")
    if (PAPER / "main.bbl").stat().st_mtime < (PAPER / "refs.bib").stat().st_mtime:
        raise SystemExit("main.bbl is older than refs.bib: build the paper again")
    with tarfile.open(OUT, "w:gz") as tar:
        for name in FILES:
            data = (PAPER / name).read_bytes()
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0  # the same bytes give the same bundle
            tar.addfile(info, io.BytesIO(data))
    print(f"{OUT.name}: {', '.join(FILES)} ({OUT.stat().st_size:,} bytes)")


def check() -> None:
    if shutil.which("pdflatex") is None:
        print("pdflatex not found: the bundle was not test-compiled")
        return
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(OUT) as tar:
            tar.extractall(tmp, filter="data")
        for _ in range(2):
            run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
                                 cwd=tmp, capture_output=True, text=True, errors="replace")
            if run.returncode != 0:
                raise SystemExit("the bundle does not compile:\n" + run.stdout[-2000:])
        log = (Path(tmp) / "main.log").read_text(errors="replace")
        problems = [line for line in log.splitlines() if "undefined" in line or "Missing" in line]
        if problems:
            raise SystemExit("the bundle compiles with problems:\n" + "\n".join(problems))
    print("the bundle compiles on its own")


if __name__ == "__main__":
    bundle()
    check()
