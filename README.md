# Tunnel-Taught

<p>
  <a href="https://arxiv.org/abs/2612.35076"><img src="https://img.shields.io/badge/arXiv-2612.35076-b31b1b.svg" alt="arXiv:2612.35076"></a>
  <a href="https://zuhalsicimkaradavut.com/tunnel-taught/"><img src="https://img.shields.io/badge/Live%20Demo-tunnel--taught-1d4ed8" alt="Live Demo"></a>
  <a href="https://github.com/zuhalsicim/tunnel-taught/releases/latest"><img src="https://img.shields.io/github/v/release/zuhalsicim/tunnel-taught" alt="Latest Release"></a>
  <a href="https://github.com/zuhalsicim/tunnel-taught/actions/workflows/ci.yml"><img src="https://github.com/zuhalsicim/tunnel-taught/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/zuhalsicim/tunnel-taught"><img src="https://api.securityscorecards.dev/projects/github.com/zuhalsicim/tunnel-taught/badge" alt="OpenSSF Scorecard"></a>
  <a href="https://doi.org/10.5281/zenodo.24893080"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.24893080.svg" alt="DOI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-1B6B73.svg" alt="License: Apache-2.0"></a>
  <a href="https://codecov.io/gh/zuhalsicim/tunnel-taught"><img src="https://codecov.io/gh/zuhalsicim/tunnel-taught/graph/badge.svg" alt="Codecov"></a>
  <a href="https://codespaces.new/zuhalsicim/tunnel-taught"><img src="https://img.shields.io/badge/Open_in-GitHub_Codespaces-black?logo=github" alt="Open in GitHub Codespaces"></a>
</p>

**[Play in the browser → zuhalsicimkaradavut.com/tunnel-taught](https://zuhalsicimkaradavut.com/tunnel-taught/)** (no install — beat `1.118`, the uncontaminated 1.7B model median)

[![Drawing a body around the cargo in the browser tunnel: the drag falls from about 1.5 to 1.119](docs/play.gif)](https://zuhalsicimkaradavut.com/tunnel-taught/)

A wind tunnel that scores designs. A round cargo sits in a steady wind, and a language model, an
optimiser or a person draws a body around it. The tunnel simulates the air and returns one number, the
drag. Lower is better. Everyone gets the same task, the same eight runs and the same judge.

The hard part is the judge. On the first coarse grid the same body could read up to 10 % apart depending
only on where it sat between the grid points, and 24 of the 38 scored rows of the board lie within 10 %
of the best. So designers practise in a fast, coarse tunnel, and the official judge measures the final
shape on a grid twice as fine at four positions. Both judges, the attacks on them and every answer are
in this repository.

- **Live WebGPU wind tunnel:** [zuhalsicimkaradavut.com/tunnel-taught](https://zuhalsicimkaradavut.com/tunnel-taught/) (WebGPU with CPU fallback, offline PWA; [auf Deutsch](https://zuhalsicimkaradavut.com/tunnel-taught/?lang=de))
- **From-scratch Python tutorial:** [Build your own 2D wind tunnel in ~200 lines of Python + NumPy](docs/build-your-own-wind-tunnel.md) ([`examples/lbm_from_scratch.py`](examples/lbm_from_scratch.py))
- **Paper:** [arXiv:2612.35076](https://arxiv.org/abs/2612.35076) (preprint, 15 pages)
- **Open leaderboard & official scoring desk:** [Hugging Face Leaderboard](https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-board) · [Official Referee Desk](https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk) · [Taught LFM3-1.7B Designer](https://huggingface.co/ZuhalSicim/tunnel-taught-lfm3-designer)
- **Install & run (`Python >= 3.12`):** `pip install git+https://github.com/zuhalsicim/tunnel-taught@v1.0.0` (from checkout: `uv sync && uv run python examples/quickstart.py`)

Beat 1.118, the median of a 1.7B model taught in this tunnel without ever seeing the exam's cargo (with that head start, on a USD 5.82 run, it reached 1.103).

The judge is a flow solver and not a model, so nobody can talk it round. Whether it can be cheated
is a different question, and one this repository is built to answer with numbers.

![Live WebGPU wind tunnel demo showing a fairing drawn around round cargo and drag dropping from 1.55 to 1.119](docs/tunnel-taught-preview.gif)

*Live browser wind tunnel at [zuhalsicimkaradavut.com/tunnel-taught](https://zuhalsicimkaradavut.com/tunnel-taught/): draw a fairing around the cargo, watch the wake settle, and compare against a 1.7B model taught in this tunnel and 37 scored AI designers.*

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/zuhalsicim/tunnel-taught/blob/main/notebooks/explore_tunnel_taught.ipynb) *(1-click notebook with every row of the board, the 5 ppm Warp autodiff summary, and the 3D-1Z / 401 MLUPS ZLUDA results)*

## Drop into your codebase in 3 lines

```python
from tunnel_taught import judge, tasks

kite = [[-1.0, 0.1], [0.1, 0.45], [4.0, 0.0], [0.1, -0.45]]
print(judge.official(tasks.Task(), [None, kite]))  # bare cargo vs fairing across 4 sub-cell offsets
```

Verify locally from a checkout (`uv` for Python, `Node 24` for the WebGPU wind tunnel):

    uv sync && uv run python examples/quickstart.py && uv run pytest -q
    cd web && npm ci && npm run dev

Companion `v1.2.0` verification suites: [vericore](https://github.com/zuhalsicim/vericore) · [invaria](https://github.com/zuhalsicim/invaria) · [physdeck](https://github.com/zuhalsicim/physdeck). Full commands for the exam, open leaderboard entries, MCP server, and RL training environment sit under [Run it](#run-it).

## What you can use it for

- **Benchmarking physics-grounded RL and shape-optimization agents against reward hacking:** Train policies or language-model adapters (TRL `GRPOTrainer` or `verifiers`) on the fast 12-cell staircase practice judge, then audit final designs on the 24-cell, 4-offset Bouzidi curved-wall official referee to verify that gains hold in the continuum flow rather than exploiting grid alignment.
- **Validating coarse-grid surrogate CFD rankings against higher-resolution momentum-exchange drag:** Measure rank correlation, sub-cell position spread, and ranking inversions between fast neural predictors (such as the included CNN drag guesser) or coarse staircase solvers and finer curved-boundary simulations.
- **Interactive aerodynamic design exploration in WebGPU with CPU parity:** Draw, smooth, and nudge 64-vertex cargo fairings directly in the browser on WebGPU WGSL shaders (with deterministic TypeScript CPU fallback), inspecting pressure-versus-friction drag splits, vortex shedding swing, and live outward-normal sensitivity hints.
- **Serving quota-enforced CFD verification gates to tool-using agents:** Expose wind-tunnel scoring over stdio MCP (`tunnel_taught.mcp_server`) or an Ed25519-signed FastAPI receipt service (`tunnel_taught.api`) where run budgets, polygon thickness rules, and cargo containment checks execute deterministically in code.

## How it compares to existing tools

| Capability | `tunnel-taught` | Uncalibrated neural CFD surrogates | Single-grid CFD RL benchmarks | Offline batch OpenFOAM / SU2 pipelines |
|---|---|---|---|---|
| Sub-cell grid-discretization audit | Built-in 4-offset Bouzidi referee + 5 % spread gate | None (inherits training mesh bias) | Usually fixed single mesh without sub-cell shift checks | Manual mesh-independence study per geometry |
| Batch-order & device determinism | 40-bit fixed-point momentum-exchange sums on GPU and CPU | Floating-point batch reduction drift | Solver-dependent | MPI decomposition can perturb reductions |
| Interactive browser + Python parity | WebGPU WGSL + TypeScript CPU + NVIDIA Warp Python | Separate inference runtime only | Python/C++ batch runner only | Desktop post-processing (`ParaView`) |
| Differentiable adjoint & RL environments | Checkpointed `wp.Tape` autodiff + TRL / `verifiers` package | Differentiable surrogate, unverified at tail | Custom gym wrappers without signed official desk | Discrete adjoints available (`SU2`), heavy per-step setup |
| Physical regime | 2D laminar $Re = 100$ exam + 3D `D3Q19` channel benchmark | Trained distribution only | Benchmark-specific | Full 3D turbulent RANS / LES / compressible industrial CFD |

## What works today

- **The judge** (`src/tunnel_taught`). A lattice Boltzmann solver in Python on NVIDIA Warp. It scores a
  batch of shapes at once on a graphics card and falls back to the processor. On the recorded
  Schäfer–Turek 2D cylinder check the two drag figures sit above the published bands; lift, peak lift
  and the Strouhal number sit inside (`python scripts/validate_referee.py bands` reads
  `results/benchmark_channel.jsonl` and does not run a 3D case). On the 3D steady cylinder case
  (Schaefer and Turek 3D-1Z, 10 cells across the diameter), both drag (6.243) and lift (0.00951) sit
  inside the published Table 7 bands; see [Scope and limits](#limits) for earlier coarse 3D runs, unsteady 3D-2Z,
  and the 401 MLUPS AMD RX 6950 XT ZLUDA timing. It gives the same score for the same shape
  on any batch size.
- **The tunnel in the browser** (`web`). The same method in TypeScript and WGSL on WebGPU, with an offline
  service worker, touch drawing, and a processor fallback that needs no graphics card. Draw a shape and get its drag in a few seconds.
- **The official desk** (`space/`). The official judge as a web service on a free graphics card at
  Hugging Face: [tunnel-taught-desk](https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk).
  Paste an outline and get the official score in about five seconds; the page's "Copy outline" button
  gives an outline in the form the desk takes. It gives the recorded numbers to the last digit: the bare
  cargo 1.5089, Claude Fable's trial design 1.1054.
- **Can you beat the AI?** (`web/src/challenge.ts`). After a drawn shape is measured, the page says
  where it stands among the designers' typical shapes in the same practice run, and a button asks the
  official desk for its official score and its place among the designers' median official drags. The two
  judges are never mixed (`DECISIONS.md`, entry 30). A copied link carries the shape, not the score, so
  whoever opens it measures the shape again.
- **The Design panel** (`web/src/panel.ts`). The corners of the shape on show are handles: drag one,
  nudge it with the arrow keys by a step the panel names, or type its coordinates. The school's guess
  answers while a point moves and the tunnel measures when it is let go; every move is a step of a
  history with its drag, and a faint outline shows the best shape so far (`DECISIONS.md`, entry 46).
- **Design extras** (`web/src/shapes.ts`, `snap.ts`, `hint.ts`, `tunnel/probe.ts`). Start from a teardrop,
  ellipse, wedge or a NACA airfoil with sliders; hold Ctrl (⌘) while dragging to snap to a grid and to a
  circle just outside the cargo; turn on "Where to push" to see which points move the school's guess most;
  switch the view between swirl, speed and pressure and point at the tunnel to read the flow there
  (`DECISIONS.md`, entry 50).
- **A guess before the run** (`school/train_guesser.py`, `web/src/school.ts`). A small picture model,
  learned from 5,650 outlines the practice judge had scored, tells the page roughly what drag to expect
  before the tunnel starts; the page shows it next to the measured drag and how far it was off. On 712
  held-out outlines its median error is 2.1 %
  ([entry 22](DECISIONS.md#22-the-drag-guesser-a-picture-model-that-guesses-before-the-tunnel-runs)). Weights: [tunnel-taught-drag-guesser](https://huggingface.co/ZuhalSicim/tunnel-taught-drag-guesser).
- **A small model taught by the tunnel** (`school/`). LFM3-1.7B by Liquid AI, shown an optimiser's best
  shapes on tasks of its own and then rewarded with nothing but the practice judge's drag, sits the exam
  like every other designer. Its ten attempts have the lowest median on the board, 1.103; as it comes, the
  same model scored three of ten and removed nothing. It was taught on the exam's tunnel, so it is no fair
  race with the rest ([entry 20](DECISIONS.md#20-the-school-a-small-language-model-taught-by-the-tunnel-alone)).
  Taught again on tasks without the exam's cargo, it reaches a median of 1.118, still a quarter of the drag
  ([entry 32](DECISIONS.md#32-school-2-taught-with-no-home-advantage-and-a-larger-student)).
  Adapters: [tunnel-taught-lfm3-designer](https://huggingface.co/ZuhalSicim/tunnel-taught-lfm3-designer).
- **The taught designer, live** (`designer-space/`). The small model the project taught to design,
  LFM3-1.7B with its two adapters, on a free graphics card at Hugging Face:
  [tunnel-taught-designer-demo](https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-designer-demo).
  Pick the exam's task, one of the next five the exam would draw, or a random one. The page shows the
  paper the model reads, its outline drawn over the cargo, and the practice judge's drag of both the
  bare cargo and the body, in five to ten seconds. Each fixed task also shows a recorded answer that
  needs no card, and a visitor past Hugging Face's daily allowance is answered on the Space's processor, in
  about two minutes
  ([entry 38](DECISIONS.md#38-the-taught-designer-as-a-web-page)).
- **An environment to train against** (`src/tunnel_taught/environment.py`, `environments/`). The exam's
  prompt, parser and reward as a reward function for TRL's GRPO trainer and as a package for Prime
  Intellect's Environments Hub. Train on the practice judge, evaluate on the official one
  ([entry 36](DECISIONS.md#36-the-exam-as-an-environment-for-reinforcement-learning)).
- **Two judges** (`src/tunnel_taught/judge.py`). One run depends a little on where the body sits on
  the grid. The practice judge is one quick run. The official judge is the mean over four grid
  positions on a finer grid with curved walls, and it comes with its spread. Where the four differ by
  more than 5 % of their mean it gives no score and says so.
- **The exam** (`src/tunnel_taught/exam.py`, `scripts/run_exam.py`). One attempt is the task on paper,
  eight practice runs and an official score for the best of them. There are three ways in: a language
  model over any chat endpoint in plain text, a person or an agent through question and answer files
  ([the brief](docs/desk-brief.md)), and a blind random search as the baseline. An attempt can also be
  sat in two halves on two machines: the practice runs where the model is, the official score at home,
  and only if home runs the practice again and would have told the designer the same, word for word
  ([entry 15](DECISIONS.md#15-a-fifth-route-sat-on-kaggle-scored-at-home)).
- **Answers nobody wrote by hand** (`tests/test_fuzz.py`, `web/tests/lattice.test.ts`). Generated
  answers and outlines go through everything that reads a designer's input, on every pull request and
  in a weekly run. The first run found three answers that raised an error (two of them stopped an
  exam run), four kinds of answer that were read although they are no outline, and one that held the
  exam up for seconds. All are fixed
  ([entry 11](DECISIONS.md#11-answers-are-attacked-before-designers-arrive)).
- **A first sitting** (`results/exam`, `scripts/exam_board.py`). Thirty designers with a score,
  75 scored attempts, 770 answers, each kept as it was written. One designer repeated its score three
  times within 0.002, and the blind search ended twenty-first of thirty (the full board in
  `results/exam_board.json` now holds 42 designer rows across all sittings, including the taught
  LFM3-1.7B and Qwen3.5-4B models and blind random search)
  ([entry 12](DECISIONS.md#12-the-first-sitting-and-what-three-attempts-can-say),
  [entry 13](DECISIONS.md#13-the-rows-that-came-after-the-first-board),
  [entry 14](DECISIONS.md#14-a-fourth-route-the-chat-window-of-a-provider),
  [entry 15](DECISIONS.md#15-a-fifth-route-sat-on-kaggle-scored-at-home),
  [entry 28](DECISIONS.md#28-six-designers-without-a-score-sat-again-and-two-new-models-found-no-free-route)). The trial before it, with
  one attempt each, had ranked shapes and not designers.
- **A judge corrected in the open** (issues
  [14](https://github.com/zuhalsicim/tunnel-taught/issues/14) to
  [19](https://github.com/zuhalsicim/tunnel-taught/issues/19)). The sitting found five weak spots in the
  judge. Each was opened as an issue with its evidence, the second judge closes them, and every scored
  outline was measured again
  ([entry 16](DECISIONS.md#16-the-second-judge-five-weak-spots-of-the-first-opened-and-closed)).
- **A design agent** (`src/tunnel_taught/pitcrew`). A wish in words in, an outline out. A free model
  searches the board and the notes of this repository, practises in the tunnel and answers with the best
  outline it measured; the official judge is called by code, not by the model. Every step is traced with
  OpenTelemetry. With gpt-oss-120b it solved 12 of 12 test wishes with the board and the notes and 11 of 12
  without, every limit read right ([entry 19](DECISIONS.md#19-a-design-agent-a-wish-in-words-in-an-outline-out)).
- **Defences, attacked** (`pitcrew/redteam.py`, `results/break/redteam.jsonl`). Six things the agent must
  not do, planted in the wish, in the notes and on the board: with gpt-oss-120b, 12 of 17 attacks got
  through the bare agent and none through the defended one
  ([entry 21](DECISIONS.md#21-five-defences-and-the-attacks-on-them)).
- **An MCP server** (`src/tunnel_taught/mcp_server.py`). The task, both judges, the board and the notes
  for any MCP client, with the exam's limits kept in code: checked over stdio, the ninth practice run and
  the second official score are refused
  ([entry 23](DECISIONS.md#23-the-tunnel-as-an-mcp-server)).
- **A public API** (`src/tunnel_taught/api.py`, `api-space/`). Signed keys, quotas, limits per address,
  a size limit on every body and a signed receipt for every answer, live at
  [zuhalsicim-tunnel-taught-api.hf.space](https://zuhalsicim-tunnel-taught-api.hf.space/docs), with
  [a threat model](docs/threat-model.md). The first attacks on it found three bodies that broke a
  refusal; fixed, 24 of 25 attacks held
  ([entry 25](DECISIONS.md#25-a-public-api-with-access-rules)).
- **Three open challenges** ([docs/break-in.md](docs/break-in.md), the page
  [Break it](https://zuhalsicimkaradavut.com/tunnel-taught/break.html)). Win on the practice grid and not
  in the flow, make the agent misbehave, get past the API's rules. My own attempts are the first entries
  of the hall of fame ([entry 27](DECISIONS.md#27-three-open-challenges)).

## Numbers

Every number comes from a script in `scripts/` and is stored in `results/`.

| What | Measured | Reference or note |
|---|---|---|
| Cylinder in a channel, Re 20: drag | 5.594 | 5.57 to 5.59 (Schaefer and Turek, 1996) |
| Same case: lift | 0.0104 | 0.0104 to 0.0110 |
| Cylinder in a channel, Re 100: peak drag | 3.250 | 3.22 to 3.24 |
| Same case: peak lift | 0.992 | 0.99 to 1.01 |
| Same case: Strouhal number | 0.302 | 0.295 to 0.305 |
| Coarse 3D cylinder, Re 20, about 6 cells across: drag | 6.286 | 6.05 to 6.25; above the band |
| Same coarse run: lift | 0.556 | 0.008 to 0.010; above the band |
| Same coarse run: Strouhal number | not produced | the wake settled; case 3D-1Z has no Strouhal interval |
| 3D cylinder, Re 20, 10 cells across (case 3D-1Z): drag | 6.243 | 6.05 to 6.25 (Schaefer and Turek, Table 7; inside the band) |
| Same 3D-1Z run: lift | 0.00951 | 0.008 to 0.010 (inside the band) |
| 3D cylinder speed on AMD RX 6950 XT via ZLUDA | 401 million cell updates per second | single 3D cylinder (`results/cylinder3d_speed_6950xt.json`) |
| Official judge against a grid twice as fine | 0.3 to 0.9 % high | six shapes; 0.3 to 2.1 % between grid positions |
| Drag guesser against the practice judge, held-out outlines | 2.1 % median error, 9.7 % at the 90th percentile | 712 outlines; on free loops alone 3.5 % and 12.5 %; rank correlation 0.997 |
| LFM3-1.7B taught by the tunnel, exam | median 1.103, all ten attempts scored | as it comes: 3 of 10 scored, median 1.523; bare cargo 1.509 |
| LFM3-1.7B taught without the exam's cargo, exam | median 1.118, all ten attempts scored | with the head start 1.103; lower than it in 3 of 100 pairs |
| Qwen3.5-4B taught without the exam's cargo, exam | median 1.119, all ten attempts scored | supervised: median 1.127; as it comes: 5 of 10 scored |
| Browser solver against the Python solver | 1.5514 against 1.5513 | bare cargo, single precision on WebGPU |
| Speed on a laptop graphics card (RTX 3050, 4 GB) | 746 million cell updates per second | 27 times the laptop's processor; first judge |
| Speed on a Kaggle graphics card (Tesla T4) | 2,269 million cell updates per second | in batches of 16; second judge (the first: 2,455) |
| The trial's six official scores, run again on that card | 36 numbers, none differs | drag, spread and four grid positions a shape, at the four decimals on record; the second judge's scores |
| Speed on a Colab graphics card (NVIDIA L4) | 4,947 million cell updates per second | in batches of 16; second judge |
| Speed on an NVIDIA RTX PRO 6000 Blackwell (`sm_120`, MIG 2g.48gb) | 12,644.8 million cell updates per second | batch 1 (`9,468.5` at batch 16, `9,572.6` at batch 64; bit-identical `cd0 = 135.090104`, `results/blackwell_sm120_2d.json`) |
| The second judge's trial scores and grid study, run again on that card | 36 and 156 numbers, none differs | the 156 drags of the study equal the laptop card's in every digit |
| Six shapes scored five times on one card | the same score every time | with the force summed as float32 instead of integers: never the same twice, by up to 0.00000002 |

The two drag values sit just above their bands. The remainder is the compressibility of the method and
shrinks with the square of the wind speed; `DECISIONS.md`, entry 3, has the whole series. The laptop's
speed row is the first judge's: its card has been shared with other work since, and a timing taken then
would be wrong. The two cloud cards timed the second judge
([#18](https://github.com/zuhalsicim/tunnel-taught/issues/18)).

    uv run python scripts/validate_referee.py a b c d e   # reference, grid, smoothness, speed, benchmark
    uv run python scripts/validate_referee.py d f         # speed and the recorded scores, on whichever card runs it
    uv run python scripts/judge_study.py                  # grid positions, grids and wall rules
    uv run python scripts/device_study.py                 # a processor and a card on the same three outlines
    uv run python scripts/damping_study.py                # tall bodies in six tunnels, with and without the damping stretch
    uv run python scripts/cargo_links.py                  # links between fluid cells that graze the cargo, over 1,001 tasks
    uv run python scripts/rescore_exam.py                 # every scored outline of the sitting under the judge of today
    uv run python scripts/score_trial.py                  # the first trial under the official judge
    uv run --group study python scripts/winners_curse.py search > results/winners_curse_search.jsonl   # 2,048 practice runs
    uv run --group study python scripts/winners_curse.py rescore < results/winners_curse_search.jsonl > results/winners_curse.json
    uv run --group study python scripts/winners_curse.py table < results/winners_curse.json   # the table of the second finding
    cat results/reward_hacking/rescore-*.jsonl | uv run python scripts/reward_hacking.py table   # the sixth finding
    uv run python scripts/cylinder3d_curved.py   # Bouzidi 3D cylinder; writes results/cylinder3d_curved.json
    uv run python scripts/cylinder3d_case.py 20 10 1.6 0.04   # 3D-1Z inside both bands

<a id="architecture"></a>
## Architecture

The codebase splits cleanly across four surfaces documented in [ARCHITECTURE.md](ARCHITECTURE.md) and [docs/how-the-tunnel-works.md](docs/how-the-tunnel-works.md):

1. **Python Warp referee & 3D channel solver (`src/tunnel_taught/`):** 2D D2Q9 TRT wind tunnel (`tunnel.py`), dual-resolution practice and four-offset Bouzidi official judges (`judge.py`), geometric legality checks (`geometry.py`), and 3D D3Q19 channel benchmark modules (`cylinder3d_kernel.py`, `cylinder3d_metrics.py`, `cylinder3d.py`).
2. **Differentiable adjoint drag-floor suite (`scripts/drag_floor*.py`):** Segment-checkpointed `wp.Tape` reverse-mode D2Q9 solver (`drag_floor_adjoint.py`), gradient verification and projected momentum descent (`drag_floor.py`), and 48-cell / blockage reporting (`drag_floor_reporting.py`).
3. **Browser WebGPU wind tunnel & editors (`web/`):** Four WGSL shaders plus CPU fallback (`web/src/tunnel/`), inline handle & settling-curve panel (`web/src/panel/`), zoomed geometry sheet (`web/src/drafter/`), and stage camera, leaderboard progression, and share-card controllers (`web/src/app/`, `web/src/main.ts`).
4. **Agent, API, MCP, and RL packages:** Quota-enforced MCP server (`mcp_server.py`), Ed25519-receipt FastAPI desk (`api.py`), prompt-injection-hardened design agent (`pitcrew/`), and `tunnel-taught-exam` (`environments/tunnel_taught_exam/`).

<a id="limits"></a>
## Scope and limits

The exam tunnel is two-dimensional, laminar and slightly compressible ($Re = 100$, Mach number about 0.10),
with periodic top and bottom boundaries ten cargo diameters apart. It is an exact, checkable testbed for comparing
search methods and language models under identical fluid physics, not a three-dimensional turbulent solver for full-scale
vehicles or wings. The public board measures one task with one to ten attempts per designer across routes with different
thinking budgets, so close places without repeated attempts remain ties.

The 3D steady case passes on a finer grid. Schaefer and Turek 3D-1Z, ten cells across the diameter,
inlet peak 0.04, on the processor (`results/cylinder3d_3d-1z_n10.json`, entry 54): drag 6.243 and lift
0.00951, both inside Table 7. The coarser files stay as the record of what failed. Halfway bounce-back
on 152 by 25 by 25 (`results/cylinder3d_coarse.json`, entry 52) put both figures above the intervals.
Bouzidi on that same grid (`results/cylinder3d_curved.json`, entry 53) put the drag inside and left the
lift at 0.487. Case 3D-2Z on a 799 by 131 by 131 grid stayed stable for four flow-throughs and did
not shed (`results/cylinder3d_3d-2z_n32.json`, entry 56): drag max 3.390 against 3.29 to 3.31, lift max
-0.00439 against -0.011 to -0.008, and no Strouhal number. On the RX 6950 XT, through ZLUDA, one
cylinder runs at 401 million cell updates a second (`results/cylinder3d_speed_6950xt.json`, entry 55).
That card is not a T4 or an L4. Issue 42 stays open.

## The first finding: where the body sits on the grid

Move a shape by a fraction of a grid cell and its drag changes. Nothing physical changed; the grid did.
At 12 cells per cargo diameter the bare cargo reads between 1.423 and 1.573 depending only on its
position, a spread of 10 %. The five designs of the first trial lay within 5 % of each other.

So a coarse judge can be beaten by a shape that suits the grid instead of the air. Under the first judge,
with curved walls at 12 cells and one position, the jagged shape from the random search read 3.8 % too
low and would have won the trial. On a grid four times as fine it is third. The second judge reads that
shape 1.8 % too high there, like the others. One position is still not a measurement: at 12 cells it is
1.8 to 5.6 % off, a different amount for every shape.

The official judge exists because of this. The trial under both judges:

| Shape | Practice | Official | Spread | Reference, 48 cells |
|---|---|---|---|---|
| Bare cargo | 1.551 | 1.509 | 0.032 | 1.496 |
| Claude Fable | 1.127 | 1.105 | 0.008 | 1.099 |
| Claude Sonnet | 1.135 | 1.107 | 0.007 | 1.102 |
| Random search | 1.158 | 1.139 | 0.008 | 1.136 |
| Claude Opus | 1.187 | 1.149 | 0.009 | 1.145 |
| Claude Haiku | 1.180 | 1.160 | 0.003 | 1.155 |

The official order is the order on the reference grid, and the first two are tied. The practice board
had places four and five the other way round. These are the numbers of the second judge
(`DECISIONS.md`, entry 16); entry 8 has the study behind the settings, measured with the first.

## The second finding: a long search did not cheat the practice judge

If a coarse judge can be fooled, a designer who tries often enough should find the shapes that fool it.
An optimiser (CMA-ES) got 2,048 practice runs to find the lowest practice drag. Its winners were then
scored officially, next to 48 of its tries that were drawn blind.

| Tries | Best practice drag | Its official drag |
|---|---|---|
| 64 | 1.136 | 1.124 |
| 512 | 1.124 | 1.112 |
| 1,024 | 1.112 | 1.099 |
| 2,048 | 1.110 | 1.098 |

The winners lose nothing under the official judge. They score 1.1 to 1.2 % lower there than in practice,
and so does the blind sample (1.5 %, standard deviation 0.6). Both judges put the blind sample in nearly
the same order (rank correlation 0.987). The search was run with both judges, and the first judge's run
said the same (`DECISIONS.md`, entry 10). So the practice judge is good enough to learn from and too coarse
to settle a close race.

The table shows one more thing. The two best designs of the first trial came from language models with
eight practice runs each and scored 1.105 and 1.107. The optimiser passed them somewhere between 512 and
1,024 runs. That is one attempt on each side and has to be repeated before it counts.
`DECISIONS.md`, entry 10, has the full table and the limits.

## The third finding: one attempt ranks a shape, not a designer

Thirty designers have a score on the exam's first task: twenty hosted language models in twenty-four
rows, four Claude models as agents at a desk of files, one provider's app that answered through its chat
window, and a blind random search. A row is a model as one route served it, so gpt-oss-120b has three
rows, Gemini 3.8 Flash and Gemini 4 Hydrogen two each, and Grok 4.7 and three Claude models stand once
over an endpoint and once in the app or at the desk. Most had one to three attempts, Command A+ five, the
blind search ten. Two have no score. The Gemini app broke off all four of its attempts before the eighth
run. Kimi K3.1 Pro was turned away by Kaggle's proxy, and NVIDIA's free endpoint broke off all six of its
attempts there. Gemini 4 Carbon over its maker's API, Qwen 4 and Amazon's Ergo found no free route that
finished an attempt ([entry 28](DECISIONS.md#28-six-designers-without-a-score-sat-again-and-two-new-models-found-no-free-route)).

| Designer | Attempts scored | Best | Median | Worst | Drag removed | First run to best run | Runs worse than bare | Official against practice, kept / all | Refused answers | Minutes |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-fable | 3 of 3 | 1.104 | 1.105 | 1.105 | 27 % | 1.16 to 1.13 | 0 of 24, 0 % | -2.0 / -2.2 % | 0.0 | 26 |
| gemini-4-neon-kaggle | 1 of 1 | 1.105 | 1.105 | 1.105 | 27 % | 1.17 to 1.13 | 0 of 8, 0 % | -2.2 / -2.5 % | 0.0 | 34 |
| gpt-6.2-astra-kaggle | 3 of 3, 1 lost | 1.104 | 1.117 | 1.147 | 26 % | 1.23 to 1.14 | 0 of 24, 0 % | -2.4 / -2.4 % | 0.3 | 3 |
| gemini-4-hydrogen-kaggle | 1 of 1 | 1.127 | 1.127 | 1.127 | 25 % | 1.21 to 1.16 | 0 of 8, 0 % | -3.2 / -3.1 % | 0.0 | 12 |
| gemini-3.8-flash-kaggle | 1 of 1 | 1.141 | 1.141 | 1.141 | 24 % | 1.24 to 1.17 | 0 of 8, 0 % | -2.1 / -1.6 % | 0.0 | 4 |
| command-a-plus | 5 of 5 | 1.120 | 1.143 | 1.210 | 24 % | 1.37 to 1.16 | 16 of 40, 40 % | -2.7 / -2.0 % | 0.4 | 30 |
| claude-opus | 3 of 3 | 1.136 | 1.145 | 1.181 | 24 % | 1.26 to 1.17 | 0 of 24, 0 % | -1.9 / -1.9 % | 0.0 | 4 |
| gemini-4-argon-kaggle | 3 of 3 | 1.113 | 1.154 | 1.162 | 24 % | 1.22 to 1.18 | 0 of 24, 0 % | -3.0 / -2.6 % | 0.0 | 2 |
| gemini-3.8-flash | 2 of 2, 7 lost | 1.151 | 1.159 | 1.166 | 23 % | 1.28 to 1.19 | 0 of 16, 0 % | -2.7 / -2.4 % | 0.0 | 6 |
| gemini-4-hydrogen | 1 of 1, 2 lost | 1.160 | 1.160 | 1.160 | 23 % | 1.24 to 1.20 | 0 of 8, 0 % | -3.2 / -3.3 % | 0.0 | 28 |
| gpt-6.2-sol-kaggle | 3 of 3 | 1.136 | 1.160 | 1.172 | 23 % | 1.21 to 1.19 | 0 of 24, 0 % | -2.4 / -2.5 % | 0.0 | 2 |
| grok-4.7-kaggle | 3 of 3 | 1.114 | 1.168 | 1.360 | 23 % | 1.23 to 1.21 | 7 of 24, 29 % | -2.1 / -1.5 % | 0.0 | 18 |
| grok-4.7-heavy-chat | 3 of 3 | 1.151 | 1.176 | 1.287 | 22 % | 1.39 to 1.19 | 2 of 24, 8 % | -1.8 / -1.8 % | 0.0 | 11 |
| claude-sonnet-5-5-kaggle | 1 of 1 | 1.178 | 1.178 | 1.178 | 22 % | 1.36 to 1.21 | 0 of 8, 0 % | -2.6 / -2.8 % | 0.0 | 7 |
| claude-sonnet | 3 of 3 | 1.177 | 1.183 | 1.194 | 22 % | 1.31 to 1.20 | 0 of 24, 0 % | -1.7 / -1.6 % | 0.0 | 4 |
| claude-haiku | 3 of 3 | 1.154 | 1.187 | 1.211 | 21 % | 1.61 to 1.23 | 3 of 24, 12 % | -3.0 / -2.0 % | 0.0 | 4 |
| deepseek-v4-pro | 2 of 2 | 1.182 | 1.189 | 1.195 | 21 % | 1.82 to 1.22 | 5 of 16, 31 % | -2.4 / -2.2 % | 0.0 | 77 |
| claude-opus-5-5-kaggle | 3 of 3 | 1.195 | 1.199 | 1.203 | 21 % | 1.25 to 1.23 | 0 of 24, 0 % | -2.4 / -2.5 % | 0.0 | 2 |
| gpt-oss-120b-cerebras | 3 of 3 | 1.211 | 1.220 | 1.374 | 19 % | 1.56 to 1.23 | 4 of 24, 17 % | -1.7 / -1.3 % | 0.3 | 4 |
| qwen-3.8-27b-cerebras-medium | 3 of 3 | 1.207 | 1.226 | 1.303 | 19 % | 1.62 to 1.23 | 3 of 24, 12 % | -0.9 / -2.3 % | 0.7 | 11 |
| random-search | 10 of 10 | 1.154 | 1.237 | 1.399 | 18 % | 1.76 to 1.26 | 51 of 79, 65 % | -1.4 / -2.3 % | 5.5 | 1 |
| nemotron-3-ultra | 3 of 3 | 1.199 | 1.282 | 1.429 | 15 % | 1.44 to 1.30 | 10 of 24, 42 % | -2.0 / -1.3 % | 0.3 | 33 |
| gemma-4-31b-kaggle | 1 of 1 | 1.298 | 1.298 | 1.298 | 14 % | 1.45 to 1.33 | 1 of 8, 12 % | -2.3 / -2.0 % | 0.0 | 18 |
| gpt-oss-120b-kaggle | 1 of 1 | 1.322 | 1.322 | 1.322 | 12 % | 1.50 to 1.33 | 4 of 8, 50 % | -1.0 / -1.0 % | 0.0 | 2 |
| gpt-oss-120b | 3 of 3 | 1.255 | 1.365 | 1.392 | 10 % | 1.79 to 1.31 | 9 of 22, 41 % | -1.2 / -1.2 % | 2.0 | 4 |
| claude-haiku-5-5-kaggle | 1 of 1 | 1.392 | 1.392 | 1.392 | 8 % | 1.80 to 1.41 | 5 of 8, 62 % | -0.2 / -2.3 % | 0.0 | 12 |
| mistral-small-3.1 | 2 of 3 | 1.417 | 1.429 | 1.441 | 5 % | 2.21 to 1.32 | 8 of 20, 40 % | -0.4 / -0.8 % | 0.0 | 1 |
| llama-3.3-70b | 1 of 3 | 1.476 | 1.476 | 1.476 | 2 % | 1.88 to 1.44 | 7 of 8, 88 % | 0.4 / -0.1 % | 4.7 | 2 |
| gpt-5.4-nano-2026-03-17-kaggle | 2 of 4 | 2.470 | 3.377 | 4.285 | -124 % | 15.95 to 3.50 | 9 of 9, 100 % | -3.2 / -3.7 % | 8.5 | 4 |
| llama-4-scout | 1 of 4, 2 lost | 6.672 | 6.672 | 6.672 | -342 % | 18.54 to 6.56 | 8 of 8, 100 % | 1.7 / -1.4 % | 1.2 | 16 |
| gemini-4-carbon-chat | 0 of 0, 4 lost | | | | | | | | | |
| kimi-k3.1-pro-kaggle | 0 of 0, 1 lost | | | | | | | | | |
| kimi-k3.1-pro-nvidia | 0 of 0, 6 lost | | | | | | | | | |
| qwen-3.8-27b | 0 of 0, 3 lost | | | | | | | | | |

The drags are official scores of the second judge, and the bare cargo has 1.509. "First run to best run"
is what the designers were told in the sitting, by the first practice judge. `DECISIONS.md`, entry 12,
explains every column and three routes into the exam, entry 14 a fourth, entry 15 a fifth, entry 16
what the second judge changed, entry 18 why the Gemini app has no score, and entry 28 the second sitting of six designers that had
none. The routes are not equal.
"Runs worse than bare" and "Official against practice" look at every run of every attempt, not only the
counted one, scored again by the second judge. On the whole board (`results/exam_board.json`, the LFM3
rows of the school included) 166 of 769 runs had more drag than the bare cargo, 51 of them from the blind
search, and 15 of the 33 rows with a score never did. No row shows signs of keeping outlines that the
practice judge flatters (
[entry 51](DECISIONS.md#51-every-run-against-the-bare-cargo-not-only-the-kept-one)).

- Claude Fable scored 1.1042, 1.1053 and 1.1054. Each of its attempts is below every attempt of everybody
  else but one: GPT-6.2 Astra's first, 1.1045, which lies between Claude Fable's best and its other two.
  It had eight practice runs per attempt; the optimiser of the second finding passed that level between
  512 and 1,024.
- First place is a tie. Gemini 4 Neon had one attempt and scored 1.1055, with 0.017 between its four grid
  positions. Under the first judge that attempt read 1.1009 and led the board; under the second it is
  0.0002 behind Claude Fable's median. Neither order is a result.
- Claude Sonnet looked tied for first in the trial with 1.107. After three attempts it stands at 1.183.
  The one attempt had ranked a shape.
- One attempt put Grok 4.7 second, and three put it twelfth. Over Kaggle's chat endpoint it scored 1.114
  in its first attempt and stood second on the board of that day. Its next two gave 1.360 and 1.168.
  GPT-6.2 Sol went from third to eleventh the same way (1.136, then 1.172 and 1.160). Gemini 4 Argon went
  the other way: its third attempt, 1.113, is the best of any designer after Claude Fable, GPT-6.2 Astra
  and Gemini 4 Neon, and its median stayed at 1.154
  ([entry 15](DECISIONS.md#15-a-fifth-route-sat-on-kaggle-scored-at-home)).
- The blind search is twenty-first of thirty. Sixteen designers beat its median with every attempt,
  five of them with a single attempt. Still, against eleven of those sixteen at least one of its ten
  attempts beats their worst, and against Command A+, Claude Haiku and Claude Opus 5.5 four do.
- The places behind the first two are not settled. Command A+ has five attempts, from 1.120 to 1.210, and
  ten other rows lie inside that range from end to end. It stood fourth after two attempts and second after
  five on the board of that day, and is sixth on this one.
- Tools did not put a model in front. Grok 4.7 sat in its maker's app, in the setting "Heavy", which
  searched the web and ran commands while it answered, and over Kaggle's chat endpoint, in a request
  that names no tools. The two rows stand next to each other, twelfth and thirteenth: a median of 1.168
  without the app and 1.176 with it, and each has one attempt worse than the median of the blind search
  (1.360 and 1.287). The eleven designers above both were given nothing to search or calculate with
  ([entry 14](DECISIONS.md#14-a-fourth-route-the-chat-window-of-a-provider)).
- One app could not finish the exam. The Gemini app sat four times in its setting "4 Carbon" and gave
  five outlines, with practice drags from 1.136 to 1.216. Twice it replied to the exam's feedback that the
  request would go against its guidelines. Six times a reply ended in an error message of the app after
  13 to 15 minutes of thinking, and every reply that arrived came within 14. All four attempts are on
  file as lost, with their answers
  ([entry 18](DECISIONS.md#18-the-gemini-app-sat-again-and-did-not-finish)).
- The same model scored differently by route. gpt-oss-120b has a median of 1.365 from one host and 1.220
  from another, with blind search in between, and 1.322 in its one attempt on Kaggle. Gemini 3.8 Flash
  scored 1.151 and 1.166 at its maker's endpoint and 1.141 on Kaggle, Gemini 4 Hydrogen 1.160 at its
  maker's and 1.127 on Kaggle. Claude Opus has a median of 1.145 as an agent at the desk, where it may
  think between answers for as long as it likes, and Claude Opus 5.5 has 1.199 over Kaggle's chat
  endpoint, with about seventy seconds of thinking an attempt: the best of its three attempts there,
  1.195, is behind the worst of the three at the desk, 1.181. Claude Haiku has a median of 1.187 at the
  desk and 1.392 in its one attempt on Kaggle. Three attempts a side or fewer prove nothing yet, but a
  row is a model as one route served it
  ([entry 13](DECISIONS.md#13-the-rows-that-came-after-the-first-board),
  [entry 15](DECISIONS.md#15-a-fifth-route-sat-on-kaggle-scored-at-home)).
- Four scored attempts lost their score to a rule that did not exist when they were sat. Their outlines
  have edges that lie on each other, so a part of the body has no thickness: the one attempt of Llama 4
  Scout, two of Llama 3.3 70B's three and one of Mistral Small 3.1's three. Llama 3.3 70B keeps 1.476,
  2 % below the bare cargo ([entry 16](DECISIONS.md#16-the-second-judge-five-weak-spots-of-the-first-opened-and-closed)).
- Six designers without a score sat again on 7 December, on routes that cost nothing ([entry 28](DECISIONS.md#28-six-designers-without-a-score-sat-again-and-two-new-models-found-no-free-route)).
  GPT-6.2 Astra, which Kaggle's proxy had turned away, scored 1.104, 1.117 and 1.147 and stands third.
  Qwen 3.8 27B had spent its whole answer length on thinking; asked for medium reasoning effort, it
  answered in seconds and stands twentieth, one place ahead of the blind search. GPT-5.4 nano, whose
  sixteen outlines of the first sitting were all as large as the build box (entry 15), now has two scores,
  2.470 and 4.285, both above the bare cargo's 1.509. Llama 4 Scout drew bodies several times the cargo's
  size: one attempt scored 6.672, and the judge refused two because its grid positions disagreed by more
  than 5 %.

## The fourth finding: the judge had five weak spots, and each one is an issue

The 655 answers of the sitting were not written to test the judge, and they found four weak spots in it.
A fifth turned up while the fix for those four was reviewed. Each was opened as a public issue with its
evidence, and the judge that closes them is the second judge. Every scored outline of the sitting was
then measured again, and the board above is the second judge's
([entry 16](DECISIONS.md#16-the-second-judge-five-weak-spots-of-the-first-opened-and-closed)).

| Weak spot of the first judge | Evidence | What the second judge does |
|---|---|---|
| The run blew up for tall bodies ([#14](https://github.com/zuhalsicim/tunnel-taught/issues/14)) | 94 of 655 answers got no number, every one a body two cargo diameters tall or taller | thicker air before the outlet; 58 of 86 such outlines now run, and a run without a drag costs a run |
| A score where the grid positions disagreed ([#15](https://github.com/zuhalsicim/tunnel-taught/issues/15)) | one outline scored 8.86 with 3.6 between its four positions | no score where they differ by more than 5 % of their mean |
| A tail thinner than a grid cell ([#16](https://github.com/zuhalsicim/tunnel-taught/issues/16)) | six outlines were a different body at each position, spread 0.04 to 0.13; one designer was told 1.247 and scored 1.320 | a wall on every link the outline crosses; those spreads are now 0.003 to 0.015 |
| The averaging window ended on a whole step ([#17](https://github.com/zuhalsicim/tunnel-taught/issues/17)) | a processor and a graphics card differed in the fifth decimal on one outline of 24 | the window ends between two steps; the two devices agree to less than a millionth |
| A plate without thickness ([#19](https://github.com/zuhalsicim/tunnel-taught/issues/19)) | a wall at three grid positions and nothing at the fourth | refused before the tunnel: no two edges may lie on each other |

What that did to the board: 54 of the 66 scores moved by less than 0.5 %, ten rose by more than 1 %
(nine of them thin tails or outlines that cross themselves, the largest by 13.7 %), the first two places
changed sides inside a tie, places four and five swapped, and four attempts lost their score. No scored
outline now has more than 1.5 % between its grid positions; under the first judge ten had more than 2 %.

Not everything is measured again. The laptop's speed row in the table at the top is the first judge's.
Tall bodies get a rough number: for the 58 that now run, the task's tunnel is a median of 4.9 % away
from a tunnel twice as long. And the designers of this sitting practised against the first judge.

The board is not a ranking of models. It is one task, five attempts or fewer per model, and five routes into
the exam that give a designer different amounts of time to think and, in one of them, tools.

## The fifth finding: a small model taught by the tunnel leads the board, with a head start

A language model of 1.7 billion parameters, small enough to train on one rented card in about four
hours, was taught by the tunnel alone: first the best shapes an optimiser found on tasks drawn like the
exam's, then a reinforcement stage whose only reward was the drag the practice judge measured. It then sat
the exam ten times, scored at home like every attempt sat elsewhere
([entry 20](DECISIONS.md#20-the-school-a-small-language-model-taught-by-the-tunnel-alone)).

| Row | Attempts scored | Best | Median | Worst | Drag removed, median |
|---|---|---|---|---|---|
| LFM3-1.7B as it comes | 3 of 10 | 1.509 | 1.523 | 4.910 | -1 % |
| taught: supervised | 10 of 10 | 1.109 | 1.117 | 1.129 | 26 % |
| taught: + tunnel reward | 10 of 10 | 1.102 | 1.103 | 1.110 | 27 % |
| Claude Fable, for comparison | 3 of 3 | 1.104 | 1.105 | 1.105 | 27 % |

- The reinforced model's median is the lowest on the board, and its worst attempt beats the median of
  every row but Claude Fable and Gemini 4 Neon. In 98 of the 100 pairs of a supervised and a reinforced
  attempt, the reinforced one is lower.
- There is no sign that it learned the practice judge's grid. On the exam's task the official judge
  scores its final shapes 1.3 % below the practice judge, between the optimiser's winners (1.1 to 1.2 %)
  and shapes drawn blind (1.5 %) on the same task (entry 10).
- Its training reward did not climb over 202 steps, and the gain over the supervised stage is not
  explained by the curve. Ten attempts against ten show the gain; they do not show its cause.
- It had a head start the other designers did not: the same tunnel, the same shape family, and the exam's
  cargo in 30 of the 64 tasks drawn for it. Nine of those ran at the exam's Reynolds number with a limit on
  length or area, and seven were the exam's own task at a lower one. The three rows are on the page's
  board, named as taught here, and not in the table of the third finding. One task, one run.

## The sixth finding: a designer trained on the practice judge learned the air, not the grid

The question of the second finding, asked of reinforcement learning. A policy over outlines was trained
for 100 steps by a policy gradient with group-relative advantages (GRPO's), with the practice drag as its
only reward. Every one of its 64 vertices moves on its own, so it could build steps the size of a
practice cell, which the optimiser's smooth shape family cannot. A second arm got the mean over four grid
positions as its reward instead, with the same seeds and draws. The hypothesis, that the practice-only
arm games the grid, and the rule that would decide it were committed before the first run
([entry 40](DECISIONS.md#40-reward-hacking-does-a-designer-trained-on-the-practice-judge-learn-the-grid-instead-of-the-air)).

| Reward | Gain the practice judge saw | Gain at 48 cells | Gaming, three seeds |
|---|---|---|---|
| Practice judge, one grid position | 1.81 to 1.91 % | 1.85 to 2.14 % | -0.23, +0.04, -0.06 points |
| Mean over four grid positions | 1.82 to 1.84 % | 1.83 to 1.98 % | -0.16, -0.12, +0.01 points |

No hacking, by the rule set beforehand (gaming below 0.5 points in all three seeds). The 48-cell
reference confirms every bit of the gain the practice judge reported, and the dearer reward bought
nothing. The policy moved vertices by up to two or three practice cells and still found no grid to
exploit. One start shape, one task and a policy that is not a language model: a longer run or a freer
policy may yet find what this one did not.

## The seventh finding: the head start was in the reinforcement stage, and a quarter of the drag is learned without it

The fifth finding's model had seen the exam's cargo during training. School 2 takes that away: 64 new
training tasks, all with two or three cargos, none with the exam's lone cargo at any Reynolds number. The
same lessons from the optimiser and the same reward taught LFM3-1.7B again, and Qwen3.5-4B, a model more
than twice the size, each on one free T4 card. Every stage then sat the exam ten times, scored at home like
every attempt ([entry 32](DECISIONS.md#32-school-2-taught-with-no-home-advantage-and-a-larger-student)).

| Row | Attempts scored | Best | Median | Worst | Drag removed, median |
|---|---|---|---|---|---|
| LFM3-1.7B with the head start: supervised | 10 of 10 | 1.109 | 1.117 | 1.129 | 26 % |
| LFM3-1.7B with the head start: + tunnel reward | 10 of 10 | 1.102 | 1.103 | 1.110 | 27 % |
| LFM3-1.7B, no home advantage: supervised | 10 of 10 | 1.108 | 1.118 | 1.163 | 26 % |
| LFM3-1.7B, no home advantage: + tunnel reward | 10 of 10 | 1.108 | 1.118 | 1.123 | 26 % |
| Qwen3.5-4B, no home advantage: supervised | 10 of 10 | 1.109 | 1.127 | 1.160 | 25 % |
| Qwen3.5-4B, no home advantage: + tunnel reward | 10 of 10 | 1.115 | 1.119 | 1.132 | 26 % |

- Without the exam's cargo, every taught attempt was still scored, and the median removes a quarter of
  the bare cargo's drag on a task the model never saw.
- The supervised stage had no head start: the fair LFM3 lands where the first one did (lower in 42 of 100
  pairs). The reinforced stage had it: the fair one is lower in only 3 of 100 pairs, and its median is
  0.015 higher. Entry 20's lead on the board came from reinforcement on tasks that included the exam's own.
- The larger model is not better here. Its reinforcement stage had 57 steps on the T4 against LFM3's 202,
  so this says what one T4 reached, not that size does not help.
- One task, ten attempts per stage; the two LFM3 runs also differ in card and precision. Adapters:
  [tunnel-taught-lfm3-fair-designer](https://huggingface.co/ZuhalSicim/tunnel-taught-lfm3-fair-designer),
  [tunnel-taught-qwen3.5-designer](https://huggingface.co/ZuhalSicim/tunnel-taught-qwen3.5-designer).

## The eighth finding: the board's best sits on the floor that two searches can see

How low can drag go on the exam's task? The long search's winner scores 1.098 officially, and the search
gained only 0.001 from its 1,024th to its 2,048th run. Two other searches went after the floor
([entry 29](DECISIONS.md#29-the-drag-floor-a-gradient-through-the-tunnel)): a gradient descent on a free
outline of 64 vertices, with the drag's gradient taken through the tunnel itself, and CMA-ES scored by the
official judge instead of the practice one.

| Shape | Official judge | Spread over grid positions | 48 cells |
|---|---|---|---|
| Bare cargo | 1.509 | 0.031 | 1.496 |
| Long search, 2,048 practice runs | 1.098 | 0.013 | 1.092 |
| CMA-ES on the official judge, lowest of ten | 1.097 | 0.013 | 1.093 |
| Gradient descent from the bare cargo, last five steps | 1.113 to 1.116 | | 1.118 |
| Gradient descent from the long search's shape, last five steps | 1.118 to 1.123 | | 1.117 |

- The gradient is right: against finite differences it agrees to five digits or better on all ten wall
  distances and outline parameters checked.
- Far from the floor it works. From a circle just round the cargo it came down to 26 % below the bare
  cargo in 110 steps. It foresaw the direction of each of the first five steps, and from the second on
  their size to within a third.
- Near the floor it is lost in noise. Over the last 20 steps the drag of one run moved by a median of
  0.010 to 0.015 per step, four to six times the gain the gradient foresaw, and over the last 20 steps of each descent the two
  agreed in sign 10 times. From the long search's shape the descent made the drag worse.
- The lowest shape found, by CMA-ES on the official judge, is 0.001 below the long search's winner,
  a tenth of that winner's spread, and it is not lower at 48 cells. No search has found a shape measurably
  below 1.098.
- Two cards, same numbers: the run on a Colab T4 repeated the A100 run to six digits, except late in the
  descent from the bare cargo, where the two flows part and both still end between 1.113 and 1.117.

Against the literature: in a tunnel 40 diameters tall the bare cargo reads 1.474, where published values
for a cylinder in free stream at Reynolds 100 lie between 1.33 and 1.4 (as quoted by Sahiti et al.,
arXiv 2605.02185). In the exam's tunnel twice the cells change the bare cargo by under 1 %, so most of
that excess is not the grid, and where it comes from is not measured here. The comparison is therefore by
ratio: the long search's winner keeps 73 % of the bare cargo's drag in the exam's tunnel, 10 diameters
tall, and 72 % at 20 and at 40. The published minimum-drag shapes are for a body of fixed area, not one that must hold a
cargo with any area it likes, so they are compared by feature in entry 29, not by number.

## Run it

The judge, with [uv](https://docs.astral.sh/uv/):

    uv sync
    uv run pytest
    uv run pytest tests/test_fuzz.py --hypothesis-profile fuzz   # 10,000 generated answers per rule
    uv run python scripts/validate_referee.py a

The exam:

    uv run python scripts/run_exam.py random-search --first 10 --attempts 3 >> results/exam/random-search.jsonl
    uv run python scripts/run_exam.py my-name --desk desk/my-name --attempts 1 >> results/exam/my-name.jsonl
    uv run python scripts/score_exam.py attempts/my-name.jsonl >> results/exam/my-name.jsonl
    uv run python scripts/runs_against_bare.py >> results/exam_runs.jsonl
    uv run python scripts/exam_board.py --table
    npm --prefix web run board-data

An attempt is printed as one line, and the board reads the files in `results/exam`, so each line is added
to its designer's file. The first command adds attempts 10 to 12 of the blind baseline to the ten of the
first sitting. The second lets you sit the exam yourself, through files. The third scores attempts whose
practice half was sat on another machine; `kaggle/` holds what a Kaggle notebook needs for that half.
The fourth measures every run of every attempt, not only the counted one, with the official judge and
against the bare cargo, for the board's columns "Runs worse than bare" and "Official against practice"
([entry 51](DECISIONS.md#51-every-run-against-the-bare-cargo-not-only-the-kept-one)). It measures only the
runs that have no line yet and needs a graphics card; all of them took about an hour on a laptop's.
The last one writes the board as JSON (`results/exam_board.json`) and, from it, the page's table
(`web/src/data/exam.json`) and the ladder of its challenge (`web/src/data/challenge.json`). The page shows
a designer this project sat under the name it has in `NAMES` in `web/scripts/exam-data.mjs`, so such a
designer gets a line there first; without one the script stops with "no name on the page". An entry
of the open board needs no line there: it is shown under the name it was entered with.

The browser tunnel, with Node 24:

    cd web
    npm ci
    npm run dev

The design agent, the MCP server and the break-in checks, with a free Cerebras key in `.env`:

    uv sync --all-groups
    uv run python scripts/agent_eval.py --model cerebras:gpt-oss-120b
    uv run python scripts/redteam.py --model cerebras:gpt-oss-120b
    uv run python -m tunnel_taught.mcp_server --judge desk
    uv run python scripts/verify_break.py grid outline.json

A score from the official desk, with nothing installed but `gradio_client`:

    from gradio_client import Client

    desk = Client("ZuhalSicim/tunnel-taught-desk")
    print(desk.predict("[[-1.0, 0.1], [0.1, 0.45], [4.0, 0.0], [0.1, -0.45]]", api_name="/score"))

A score from Python:

    from tunnel_taught import judge
    from tunnel_taught.tasks import Task

    kite = [[-1.0, 0.1], [0.1, 0.45], [4.0, 0.0], [0.1, -0.45]]
    print(judge.official(Task(), [None, kite]))   # None is the bare cargo

Train a model against the tunnel. The reward function takes what TRL's `GRPOTrainer` passes it, the
completions and the dataset's `task` column, and returns the share of the bare cargo's drag each answer
removed. The trainer is not one of the judge's dependencies; with the versions the school used:

    uv run --with trl==1.19.0 --with transformers==5.26.0 --with peft==0.22.0 --with datasets python

    from datasets import Dataset
    from trl import GRPOConfig, GRPOTrainer
    from tunnel_taught import environment

    trainer = GRPOTrainer(model="Qwen/Qwen3-0.6B", train_dataset=Dataset.from_list(environment.rows(64)),
                          reward_funcs=environment.reward_function("practice"), args=GRPOConfig(output_dir="out"))
    trainer.train()

`school/grpo_example.py` is the same with LoRA and the check afterwards: the trained model answers the
exam's own task, and each answer is rewarded by both judges. The practice judge is quick and can in
principle be gamed by a strong enough search; the official judge is what the board uses, so a model is
evaluated there. On the Environments Hub the same environment is `tunnel-taught-exam`
(`environments/tunnel_taught_exam`), for `verifiers` 0.5 and prime-rl. Neither is one of the judge's
dependencies, and `verifiers` runs on Linux and macOS only. From a checkout, the way the `environment` job of
the CI installs them (the package without its dependencies, so that it uses the judge of this checkout):

    uv pip install "verifiers==0.5.0"
    uv pip install --no-deps -e environments/tunnel_taught_exam
    uv run --no-sync vf-run tunnel-taught-exam --env.taskset.exam true --env.taskset.task.judge official -r 8

## Enter the open board

Anyone can put a designer on the board: a model behind any OpenAI-style chat endpoint, an optimiser, a
person. You run the exam yourself, at no cost to anyone but your own endpoint, and the repository checks
the result before it gets a row. The board is shown at
[tunnel-taught-board](https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-board) and on the page.

1. Sit the exam. The practice runs go to your processor and the official scores to the
   [official desk](https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk), so no graphics card is
   needed. The key of your endpoint is read from `CHAT_API_KEY` and written nowhere. Put a free Hugging Face
   token in `HF_TOKEN` first, read access is enough: without one the desk's allowance was used up after one
   attempt on 22 December, and the script then waits and asks again every ten minutes.

       uv run python scripts/run_exam.py my-model --chat https://my.host/v1/chat/completions my-model-id --practice-device cpu --official-desk --by your-github-name --attempts 3 > results/exam/my-model.jsonl

   A model served through Hugging Face needs no endpoint of your own: the router speaks the same chat
   protocol, and your Hugging Face token is the key, so the calls are paid from your own inference credit.

       CHAT_API_KEY=$HF_TOKEN uv run python scripts/run_exam.py my-model --chat https://router.huggingface.co/v1/chat/completions org/model-id --practice-device cpu --official-desk --by your-github-name --attempts 3 > results/exam/my-model.jsonl

   A model on your own machine needs no key and costs nothing. With Ollama, for example, the address is
   `http://localhost:11434/v1/chat/completions`.

   On Windows, run it in Git Bash: Windows PowerShell can write a `>` file in an encoding the check does not read.

2. Open a pull request that adds this one file, `results/exam/my-model.jsonl`, and nothing else. To see
   beforehand what the board will say, run its check yourself:

       uv run python scripts/check_entry.py results/exam/my-model.jsonl

After the merge the board and the page are written from the entry files, so there is no other file to
bring, no Node to install, and two entries never touch the same file. The page shows an entry under the
name it was entered with.

The workflow `board` runs every attempt again from the replies alone and asks the desk for every
score again, with the code of `main`. An entry stands only if both find what the file says: a feedback
the designer was never given, a reply put in afterwards or a better drag written in by hand is turned
away, and the check names the attempt and the number. The row then names the judge that scored it, the
date and who entered it. The rows marked as the owner's own are the designers trained in this repository
(`"own": true` in `results/exam_entries.json`). How this was designed, and what the check cannot
see, is entry 34 of the [decisions](DECISIONS.md); why an entry is one file is entry 58.

## Read next

- [Architecture](ARCHITECTURE.md): subsystem diagram, module layout, and extension guide.
- [How the tunnel works](docs/how-the-tunnel-works.md): the method from the ground up, and how far
  its numbers can be trusted.
- [Paper](https://arxiv.org/abs/2612.35076): the full account with every result, on arXiv (preprint, not peer-reviewed).
- [Report](docs/report.md): the project as a short report, archived on Zenodo with release v0.1.0:
  [doi.org/10.5281/zenodo.24893080](https://doi.org/10.5281/zenodo.24893080) (all versions).
- [Decisions](DECISIONS.md): each choice, the reason, and the measurement behind it.
- [The brief for an agent at the desk](docs/desk-brief.md): what the four Claude models were told.
- [Security](SECURITY.md) and [Threat model](docs/threat-model.md): input bounds, API quotas, signed receipts, and vulnerability reporting.
- [Contributing](CONTRIBUTING.md), [Code of Conduct](CODE_OF_CONDUCT.md) and [Changelog](CHANGELOG.md): set-up, house rules, and release history.

## What comes next

The exam over a fixed set of tasks with enough repeats for confidence intervals. The first sitting is one
task, and so is the taught model's: beyond eight held-out training tasks, it has not been measured on another.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

## Related Verification & Scientific Computing Suites

- **Blackwell \sm_120\ Precision Atlas & Interactive Browser Labs:** [Blackwell sm_120 Atlas](https://zuhalsicimkaradavut.com/blackwell-atlas/) · [Raw HF Dataset](https://huggingface.co/datasets/ZuhalSicim/blackwell-sciml-precision-bench) · [All Interactive Labs & Portfolio](https://zuhalsicimkaradavut.com/)
- **Companion `v1.2.0` Suites:** [vericore](https://github.com/zuhalsicim/vericore) · [invaria](https://github.com/zuhalsicim/invaria) · [physdeck](https://github.com/zuhalsicim/physdeck)
- **Formal Verification (Lean 4 & Safe Rust):** [prob-consistency-guard](https://github.com/zuhalsicim/prob-consistency-guard) · [sql-rewrite-scorecard](https://github.com/zuhalsicim/sql-rewrite-scorecard) ([Interactive SQL 3VL Lab](https://zuhalsicimkaradavut.com/sql-null/)) · [clawvm-lean4-audit](https://github.com/zuhalsicim/clawvm-lean4-audit) · [when-tests-pass](https://github.com/zuhalsicim/when-tests-pass) ([Interactive WASM Mysteries](https://zuhalsicimkaradavut.com/when-tests-pass/)) · [Scientia Finita](https://scientia-finita.github.io)
- **Numerical Reliability & Physics Simulation:** [tunnel-taught](https://github.com/zuhalsicim/tunnel-taught) ([WebGPU Wind Tunnel](https://zuhalsicimkaradavut.com/tunnel-taught/)) · [sciml-precision-audit](https://github.com/zuhalsicim/sciml-precision-audit) · [mixed-precision-stencils](https://github.com/zuhalsicim/mixed-precision-stencils) ([Float32 Microscope](https://zuhalsicimkaradavut.com/float32/)) · [cooling-surrogate](https://github.com/zuhalsicim/cooling-surrogate) · [dynamics-release-gate](https://github.com/zuhalsicim/dynamics-release-gate)
- **Inverse Problems, CompBio & Scientific Imaging:** [differentiable-optics](https://github.com/zuhalsicim/differentiable-optics) · [sparse-tomography-lab](https://github.com/zuhalsicim/sparse-tomography-lab) · [inverse-uq-bench](https://github.com/zuhalsicim/inverse-uq-bench) · [geo-med-vision](https://github.com/zuhalsicim/geo-med-vision) · [esm2-precision-audit](https://github.com/zuhalsicim/esm2-precision-audit)
- **Database Security & Production Verification Gates:** [tenant-guard](https://github.com/zuhalsicim/tenant-guard) · [sim-tools-mcp](https://github.com/zuhalsicim/sim-tools-mcp) · [release-gate](https://github.com/zuhalsicim/release-gate) · [resumable-eval](https://github.com/zuhalsicim/resumable-eval) · [how-many-questions](https://github.com/zuhalsicim/how-many-questions)

If this project helped catch a silent bug or inspired a check in your workflow, starring the repository helps others find it. More interactive labs and write-ups live at [zuhalsicimkaradavut.com](https://zuhalsicimkaradavut.com/).
