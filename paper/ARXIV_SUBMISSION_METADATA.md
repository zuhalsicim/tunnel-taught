# arXiv Submission Pack (`tunnel-taught`, `cs.LG`)

- **Upload File:** `C:\Users\nuba\.gemini\antigravity\scratch\tunnel-taught\paper\arxiv-source.tar.gz` (`741,534` bytes; `main.tex`, `numbers.tex`, `main.bbl`, and all 7 figures; `\pdfoutput=1` on line 1; test-compiled twice independently with `pdflatex`, `0` errors, `0` warnings).
- **PDF Preview:** `C:\Users\nuba\.gemini\antigravity\scratch\tunnel-taught\paper\main.pdf` (`15` pages, Page 1 designed as a standalone title + abstract + vortex-street vs. `$5.82` fairing teaser card, plus a 6-row Field Notes table of verified surprises and quotes).
- **Endorsement Status:** **Cleared** (`cs.LG` endorsed by Philipp Holl on 20 Dec 2026, confirmed by `help@arxiv.org`).
- **Primary Category:** `cs.LG` (Machine Learning)
- **Optional Cross-List:** `physics.flu-dyn` (Fluid Dynamics; add only if arXiv allows without extra endorsement hold)
- **Paper License on arXiv:** **`CC BY 4.0`** (allows educators, blogs, alphaXiv, and HF Daily Papers to reuse Figure 1 with credit; code stays `Apache-2.0` + `NOTICE`).

## Recommended Launch Schedule (Peak Visibility)

- **Target Announcement:** **Tuesday 5 January 2027 at 20:00 ET** (`Wednesday 6 Jan, 02:00 CET`) or **Wednesday 6 January 2027 at 20:00 ET** (`Thursday 7 Jan, 02:00 CET`).
- **When to press Submit:** **Monday 4 January 2027 before 14:00 ET (`20:00 CET`)** (or **Friday 1 Jan / Saturday 2 Jan**, keeping in mind Friday 14:00 ET through Monday 14:00 ET lands in Monday's crowded dump; submitting **Monday 14:05 ET to Tuesday 14:00 ET** hits Tuesday's clean announcement slot!). Allow a 1 to 2 day moderation buffer for first-time submitters.
- **Avoid:** Christmas week (21 to 28 Dec 2026) and Monday's 20:00 ET weekend-backlog batch.

## Copy-Paste Fields for `https://arxiv.org/submit`

**Title:**
```text
Tunnel-Taught: Mirroring Frontier Rankings in a Wind Tunnel, Then Matching Them for $5.82
```

**Authors:**
```text
Zuhal Karadavut, Yücel Numan Karadavut
```
*(ORCID linked to account: `0009-0008-0228-3282`)*

**Abstract (1,425 characters, `< 1,920` arXiv limit, exact plain-text match to PDF):**
```text
Physics simulators offer deterministic rewards for language models, yet every solver is a finite discretisation with grid and boundary weak spots. We evaluate an open 2D/3D lattice Boltzmann wind tunnel validated on the Schaefer-Turek benchmark across 29 untuned models, 2,048 smooth CMA-ES runs, 5 ppm reverse-mode autodiff, and fine-tuned 1.7B-4B models. The cheap 12-cell practice judge tracks the 24-cell curved-wall official judge tightly (Spearman rho = 0.987 over 48 blind shapes), and the uncontaminated exam ranks the same top three untuned models as December 2026 general intelligence leaderboards (Claude Fable, Gemini 4 Neon, GPT-6.2 Astra). Three surprises emerge. First, 655 non-adversarial model answers exposed five simulator bugs that smooth search missed; patching them cut max sub-cell offset spread from 3.60 to 0.017 in C_D. Second, LFM3-1.7B trained on tunnel drag for USD 5.82 suppresses von Karman shedding to tie the top frontier median (1.103 vs. 1.105, over 20x faster: 1.2 vs. 25.7-33.5 min); a leakage audit caught 7/64 tasks sharing the exam cargo at lower Re, and retraining with zero overlap keeps SFT intact (1.118) while shifting GRPO from rank 1 to 6 of 38 (1.118). Third, exact 5 ppm autodiff climbs uphill from the drag floor (1.099 to 1.118-1.123) because shedding noise exceeds the gradient 4-5x. Code, data, and a live WebGPU wind tunnel: https://zuhalsicimkaradavut.com/tunnel-taught/
```

**Comments:**
```text
15 pages, 7 figures, 8 tables. Live WebGPU wind tunnel: https://zuhalsicimkaradavut.com/tunnel-taught/ | Code & data (Apache-2.0): https://github.com/zuhalsicim/tunnel-taught | Zenodo: https://doi.org/10.5281/zenodo.24893080
```

**DOI (journal version only — leave blank):**
```text
(leave blank; software/data Zenodo DOI is placed in Comments above)
```

## Day-0 Launch Checklist (Once arXiv ID `2701.XXXXX` Is Live)

1. **Attach artifacts automatically on Hugging Face:** Add `https://arxiv.org/abs/2701.XXXXX` to `README.md` of Spaces `ZuhalSicim/tunnel-taught`, `ZuhalSicim/tunnel-taught-desk`, `ZuhalSicim/tunnel-taught-designer-demo`, `ZuhalSicim/tunnel-taught-board`, dataset `ZuhalSicim/tunnel-taught-results`, and models `tunnel-taught-lfm3-designer` / `tunnel-taught-lfm3-fair-designer` / `tunnel-taught-qwen3.5-designer`.
2. **Claim & submit to Hugging Face Daily Papers within 7 days:** Open `https://huggingface.co/papers/2701.XXXXX`, click **Claim authorship**, then submit at `https://huggingface.co/papers/submit`.
3. **Update `CITATION.cff`, repo `README.md`, and `zuhalsicimkaradavut.com`** with the live arXiv link.
4. **Write your own short human posts (zero AI prose):** Post `fig_wake.png` plus 3 to 4 plain sentences linking the paper and the playable WebGPU wind tunnel on Show HN (Tuesday or Wednesday morning US ET, ~15:00 CET), X, Bluesky, and alphaXiv.
5. **Quick pre-upload human sanity check:** Skim the final `main.pdf` and all 30 entries of `refs.bib` one last time, especially the December 2026 model-name references and Artificial Analysis top-3 comparison in Section 4.
