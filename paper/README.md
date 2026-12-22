# Paper (preprint, [arXiv:2612.35076](https://arxiv.org/abs/2612.35076), cs.LG)

About 13 pages plus references (15 pages total, 7 built-in figures, 8 tables including Key Findings at a Glance and Field Notes), laid out like a NeurIPS
workshop paper. Authors: Zuhal Karadavut and Yücel Numan Karadavut, both independent researchers.
On arXiv since 22 December 2026 (version 1, submitted on 21 December). The text here is version 2: version 1
said that 7 of the 64 training tasks shared the exam's cargo, and it was 30 (`make_numbers.py` now counts them
from the draw).

Build, from the repository root:

```
uv run python paper/make_numbers.py                                  # paper/numbers.tex, every number of the paper
uv run --with matplotlib python paper/make_figure.py                 # paper/board.pdf, Figure 3
uv run --with matplotlib --with pillow python paper/make_extra_figures.py  # Figures 1, 2, 4, 5, 6, 7
cd paper && latexmk -pdf main.tex                                    # or: pdflatex main && bibtex main && pdflatex main && pdflatex main
cd .. && uv run python paper/make_arxiv.py                           # paper/arxiv-source.tar.gz for arXiv (not committed)
```

For double-blind review (OpenReview or TMLR), flip `\anonymousfalse` to `\anonymoustrue` right before
`\title` in `paper/main.tex` to anonymize the author list, omit author contributions, and replace the
GitHub and Zenodo links with `[anonymized for double-blind review]`.

The arXiv bundle holds `main.tex`, `numbers.tex`, `main.bbl`, and all seven figure files (`board.pdf`,
`fig_wake.png`, `fig_judge_audit.pdf`, `fig_outlines.pdf`, `fig_pareto.pdf`, `fig_rh_and_floor.pdf`, and
`fig_their_shapes.png`): arXiv does not run BibTeX, so it gets the `.bbl` from the build above. The script
compiles the bundle on its own in a temporary folder when `pdflatex` is installed.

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
three-dimensional runs are read from `results/cylinder3d_coarse.json` (entry 52),
`results/cylinder3d_3d-1z_n10.json` (entry 54, passed 3D-1Z), `results/cylinder3d_speed_6950xt.json` (entry
55, ZLUDA speed check), and `results/cylinder3d_3d-2z_n32.json` (entry 56, Re 100 3D-2Z status). The
adversarial and security audit numbers are read from `results/break/` (`hall-of-fame.json`, `redteam.jsonl`,
`api_attacks_round1.jsonl`, `api_attacks.jsonl`, `grid_break.json`, `grid_candidate.json`; entries 21, 25,
and 27). The drag floor (the
gradient descent through the tunnel and CMA-ES on the official judge, entry 29) is read from
`results/drag_floor/summary.json`, written from the run's files by the command below (to a temporary
file first, so a failed run leaves the old one whole); `make_numbers.py` checks that its long-search score
equals the one of section 3.

```
uv run python scripts/drag_floor.py summary results/drag_floor > summary.tmp && mv summary.tmp results/drag_floor/summary.json
```

## Status

- The second author (Yücel Numan Karadavut) has reviewed the paper, and the steady 3D-1Z benchmark has
  passed (`results/cylinder3d_3d-1z_n10.json`, entry 54). The unsteady 3D-2Z benchmark at Re 100 remains
  open (`results/cylinder3d_3d-2z_n32.json`, entry 56, issue #42) and is reported as such.
- The Qwen3.5-4B reference cites the model card at the revision used (851bf6e8); swap it for a technical
  report if one is published.
- arXiv: category cs.LG, second category cs.AI; the code is Apache-2.0.
- For a workshop instead: swap the preamble for the workshop's own style file (ML4PS uses the NeurIPS one);
  the body needs no change.
- References: all 30 references were verified (Crossref, arXiv, NeurIPS/ICML/ICLR proceedings, publisher pages). Notes:
  Schaefer and Turek is in volume 48 of Notes on Numerical Fluid Mechanics (not 52) and has three more
  co-authors; Skalse et al. is titled "Reward Gaming" in the NeurIPS proceedings; the ICLR 2022 venue of LoRA
  was confirmed on OpenReview in review; Warp is cited as its GTC 2022 talk, as its repository asks; Solver-as-Teacher
  (arXiv:2611.37497), AeroTransformer (arXiv:2604.18062), Solver-in-the-Loop (NeurIPS 2020), DrivAerNet++
  (NeurIPS 2024), AirfRANS (NeurIPS 2022), Baqué et al. (ICML 2018), and Ahmed et al. (SAE 1984) cover the
  SciML, aerodynamic surrogate, and canonical bluff-body literature.
