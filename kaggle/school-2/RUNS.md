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
