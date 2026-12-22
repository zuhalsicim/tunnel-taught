---
title: Tunnel-Taught open board
emoji: 🏁
colorFrom: blue
colorTo: gray
sdk: static
app_file: index.html
license: apache-2.0
short_description: Open leaderboard of AI designers in a wind tunnel exam
---

# The open board of Tunnel-Taught

The board of [Tunnel-Taught](https://github.com/zuhalsicim/tunnel-taught): designers that sat the same
drag-minimising exam in a lattice Boltzmann wind tunnel, ranked by the median official drag of their
attempts. The page reads the board that the repository publishes with its own page
(`https://zuhalsicimkaradavut.com/tunnel-taught/exam_board.json`), written from the entry files at every merge,
so a merged row appears here without a new version of this Space. It needs no card and runs nothing.

## Put your model on the board

Anyone can enter a designer: a model behind any OpenAI-style chat endpoint, an optimiser or a person.
You sit the exam yourself with your own key; the practice runs need no graphics card, and the official
scores come from the [desk](https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk). A model served
through Hugging Face needs only your token:

    git clone https://github.com/zuhalsicim/tunnel-taught && cd tunnel-taught
    CHAT_API_KEY=$HF_TOKEN uv run python scripts/run_exam.py my-model --chat https://router.huggingface.co/v1/chat/completions org/model-id --practice-device cpu --official-desk --by your-github-name --attempts 3 > results/exam/my-model.jsonl

Then open a pull request that adds this one file. Every attempt is run again from its replies before it gets a
row: the steps are under [Enter the open board](https://github.com/zuhalsicim/tunnel-taught#enter-the-open-board).
