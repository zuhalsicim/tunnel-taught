# Workshop paper (draft)

Four pages plus references, laid out like a NeurIPS workshop paper. Not submitted anywhere.

Build, from the repository root:

```
uv run python paper/make_numbers.py                  # paper/numbers.tex, every number of the paper
uv run --with matplotlib python paper/make_figure.py # paper/board.pdf, Figure 1
cd paper && latexmk -pdf main.tex
```

## Where the numbers come from

The text uses no typed numbers for results: every one is a macro in `numbers.tex`, written by
`make_numbers.py` from `results/`. The script prints its checks (rank correlation 0.987, 66 rescored
attempts, 655 answers). Four numbers come from measurements whose raw lines are in issues 14 and 15, not in
`results/`; the script writes them by hand and names the DECISIONS.md entry they were checked against
(58 of 86 failed outlines now run; the block scored 8.86 with 3.6 between offsets). The figure script
asserts that every row's median equals `results/exam_board.json`.

Facts of method that are not results (LoRA rank 32, 16 x 16 CMA-ES lessons, eight answers per task, the
-1 and -0.5 penalties, one A10) are checked against DECISIONS.md entry 20.

## Still open before submission

- Four yellow placeholders: the authors' contributions (CRediT) and the second author's affiliation in the
  title block, plus School 2 (retrain without the exam's task family), the drag floor, and the
  reward-hacking test.
- Second author's part: Yücel Numan Karadavut owns the 3D tunnel (D3Q19 solver validated against the
  Schaefer and Turek 3D cylinder cases), issue #42. Not started in the paper and not to be written as done.
  If the 3D validation is finished before submission it goes in as a section by him; otherwise the
  contributions line stays for Zuhal to fill.
- Swap the preamble for the workshop's own style file (ML4PS uses the NeurIPS one); the body needs no change.
- References: all 22 were looked up (Crossref, arXiv, publisher pages). Notes: Schaefer and Turek is in
  volume 48 of Notes on Numerical Fluid Mechanics (not 52) and has three more co-authors; Skalse et al. is
  titled "Reward Gaming" in the NeurIPS proceedings; the ICLR 2022 venue of LoRA was confirmed on OpenReview in review; Warp is cited as its GTC 2022 talk, as its repository asks.
