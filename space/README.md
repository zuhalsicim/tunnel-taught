---
title: Tunnel-Taught official desk
emoji: 💨
colorFrom: blue
colorTo: gray
sdk: gradio
sdk_version: 6.33.0
python_version: '3.12'
app_file: app.py
license: apache-2.0
short_description: Official drag of one outline in the wind tunnel
---

# The official desk of Tunnel-Taught

Send one outline and get the score of the official judge of
[Tunnel-Taught](https://github.com/zuhalsicim/tunnel-taught): the drag of the cargo with your fairing,
measured at 24 cells per cargo diameter with curved walls, at four positions of the body on the grid.
The answer is the mean of the four, their spread, and the four drags. An outline the exam's rules refuse
gets the reason and no run.

The input is JSON, the corners of a closed polygon in cargo diameters: `[[x, y], [x, y], ...]`. The cargo
sits at the origin with diameter 1. Leave it empty for the bare cargo (1.5089).

The package is installed from one commit of the repository (`requirements.txt`), so every score names the
code that gave it. The same outlines give the same four decimals here as on the three other cards the
project was measured on.
