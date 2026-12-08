---
title: Tunnel-Taught taught designer
emoji: 💨
colorFrom: blue
colorTo: gray
sdk: gradio
sdk_version: 6.33.0
python_version: '3.12'
app_file: app.py
license: apache-2.0
short_description: A small model taught by a wind tunnel designs a fairing
models:
- LiquidAI/LFM3-1.7B
- ZuhalSicim/tunnel-taught-lfm3-designer
---

# Ask the taught designer

[Tunnel-Taught](https://github.com/zuhalsicim/tunnel-taught) is a wind-tunnel exam: a designer draws one
closed outline around round cargo, and a 2D lattice Boltzmann tunnel measures the drag of the body. This
page asks the designer that the project taught: LFM3-1.7B with two LoRA adapters, one learned from the best
shapes an optimiser found and one from reinforcement with the tunnel's drag as the only reward
([the adapters](https://huggingface.co/ZuhalSicim/tunnel-taught-lfm3-designer)).

Pick the exam's own task, one of the next five the exam's rule draws with its seed, or a random one. The
page shows the paper the model reads, the model's outline drawn over the cargo, and the practice judge's
drag of the body against the bare cargo. Both run on the card ZeroGPU lends for one call.

The model answers once here. In the exam it has eight practice runs with feedback, and only its best shape
goes to the official judge. For the official score of an outline for the exam's own task, paste it at the
[official desk](https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk).

More: [the project page](https://zuhalsicimkaradavut.com/tunnel-taught/).
