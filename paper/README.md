# Paper (preprint for arXiv, cs.LG)

About five and a half pages plus references, laid out like a NeurIPS workshop paper. Authors: Zuhal Sicim
Karadavut and Yücel Numan Karadavut, both independent researchers. Not posted yet.

Build, from the repository root:

```
uv run python paper/make_numbers.py                  # paper/numbers.tex, every number of the paper
uv run --with matplotlib python paper/make_figure.py # paper/board.pdf, Figure 1
cd paper && latexmk -pdf main.tex
cd .. && uv run python paper/make_arxiv.py           # paper/arxiv-source.tar.gz for arXiv (not committed)
```

The arXiv bundle holds `main.tex`, `numbers.tex`, `main.bbl` and `board.pdf` only: arXiv does not run
BibTeX, so it gets the `.bbl` from the build above. The script compiles the bundle on its own in a
temporary folder when `pdflatex` is installed.

## Where the numbers come from

The text uses no typed numbers for results: every one is a macro in `numbers.tex`, written by
`make_numbers.py` from `results/`. The script prints its checks (rank correlation 0.987, 66 rescored
attempts, 655 answers). Four numbers come from measurements whose raw lines are in issues 14 and 15, not in
`results/`; the script writes them by hand and names the DECISIONS.md entry they were checked against
(58 of 86 failed outlines now run; the block scored 8.86 with 3.6 between offsets). The figure script
asserts that every row's median equals `results/exam_board.json`.

Facts of method that are not results (LoRA rank 32, 16 x 16 CMA-ES lessons, eight answers per task, the
-1 and -0.5 penalties, one A10) are checked against DECISIONS.md entry 20. School 2 (the retrain without
the exam's cargo, LFM3-1.7B and Qwen3.5-4B on one T4) is read from `results/school/lfm3-1.7b-fair/` and
`results/school/qwen3.5-4b-fair/`, checked against entry 32; the script asserts that each report's exam
medians equal the board's. The reward-hacking test is read from `results/reward_hacking/rescore-*.jsonl`
(entry 40): the script recomputes the gaming of every checkpoint and the pre-registered rule, and stops
unless the verdict is "no hacking", as in the entry. The policy's settings in the text (width 0.02, 64
vertices, groups of 8 and their mirrors, 100 steps, the 1.0 and 0.5 point thresholds) are the entry's. The
coarse 3D cylinder run is read from `results/cylinder3d_coarse.json` (entry 52). The drag floor (the
gradient descent through the tunnel and CMA-ES on the official judge, entry 29) is read from
`results/drag_floor/summary.json`, written from the run's files by the command below (to a temporary
file first, so a failed run leaves the old one whole); `make_numbers.py` checks that its long-search score
equals the one of section 3.

```
uv run python scripts/drag_floor.py summary results/drag_floor > summary.tmp && mv summary.tmp results/drag_floor/summary.json
```

## Still open before posting

- The second author reads the paper, including his line in the author contributions (the D3Q19 solver and
  its coarse cylinder run, issue #42 and DECISIONS.md entry 52; validation; review). If the 3D validation
  is finished before posting it can go in as a section by him; until then the paper calls the 3D run a
  coarse measurement, not a passed benchmark.
- The Qwen3.5-4B reference cites the model card at the revision used (851bf6e8); swap it for a technical
  report if one is published.
- arXiv: category cs.LG (cross-list physics.flu-dyn if wanted), license of the paper chosen at upload; the
  code is Apache-2.0. First-time submitters to cs.LG may need an endorsement.
- For a workshop instead: swap the preamble for the workshop's own style file (ML4PS uses the NeurIPS one);
  the body needs no change.
- References: all 22 earlier ones were looked up (Crossref, arXiv, publisher pages). Notes: Schaefer and
  Turek is in volume 48 of Notes on Numerical Fluid Mechanics (not 52) and has three more co-authors;
  Skalse et al. is titled "Reward Gaming" in the NeurIPS proceedings; the ICLR 2022 venue of LoRA was
  confirmed on OpenReview in review; Warp is cited as its GTC 2022 talk, as its repository asks.
