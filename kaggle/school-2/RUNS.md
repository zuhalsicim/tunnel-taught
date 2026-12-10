# School 2 runs

Written on 8 December 2026 at about 10:40, while Kaggle version 5 was still training and before any result of it
was read.

- Kaggle version 5 (commit f3de0c9, two T4 cards, started 01:43): LFM3-1.7B on one card, Qwen3.5-4B on the other.
- Colab (her Ultra account) was tried for Qwen3.5-4B from 10:14 to 10:30: A100, H100, G4 and L4 were all
  unavailable and each try fell back to a T4, so no Colab run was started.

Which Qwen3.5-4B run counts, decided now: the Kaggle version 5 run counts if its GRPO stage completes (its step
limit or its 8.8 hours). A later run on another card (Colab or elsewhere, same commit's settings apart from the
card) counts only if the version 5 run fails. If both complete, both are reported, and the version 5 run is the
board's row.

## LFM3-1.7B

- Kaggle versions 5 and 6 ran out of memory in its training (first supervised pass, then first GRPO pass); the
  fixes are in `kaggle/school_2.py`.
- Colab, first run (commit 23a29c4, one T4, started 8 December at about 15:13): lost. It finished training,
  GRPO 202 of 202 steps in 7 hours 3 minutes, but it wrote to the runtime's disk only, and the runtime was gone
  by 9 December 09:15, with the tar. What its console still showed, on the eight held-out training tasks after
  GRPO: 98.4 % of answers read as an outline, 92.2 % ran, mean share of drag removed 10.4 %, best answer of a
  task 13.5 % at the median. These figures have no files behind them and back no row.
- Colab, second run (same commit, one T4, started 9 December at about 09:25, results copied to Drive): GRPO
  202 of 202 steps, the exam sat in the same run. This run is the board's row.
