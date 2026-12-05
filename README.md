# Tunnel-Taught

A wind tunnel that scores designs, and the experiments built around it.

A round cargo sits in a steady wind. A designer draws a body around it. The tunnel simulates the air
around the body and returns one number, the drag coefficient. Lower is better. Language models,
optimisers and people get the same task, the same number of tunnel runs and the same judge.

The judge is a flow solver and not a model, so nobody can talk it round. Whether it can be cheated
is a different question, and one this repository is built to answer with numbers.

## What works today

- **The judge** (`src/tunnel_taught`). A lattice Boltzmann solver in Python on NVIDIA Warp. It scores a
  batch of shapes at once on a graphics card and falls back to the processor. It reproduces the
  published cylinder benchmark and gives the same score for the same shape on any batch size.
- **The tunnel in the browser** (`web`). The same method in TypeScript and WGSL on WebGPU, with a
  fallback that needs no graphics card. Draw a shape and get its drag in a few seconds.
- **Two judges** (`src/tunnel_taught/judge.py`). One run depends a little on where the body sits on
  the grid. The practice judge is one quick run. The official judge is the mean over four grid
  positions on a finer grid with curved walls, and it comes with its spread.
- **The exam** (`src/tunnel_taught/exam.py`, `scripts/run_exam.py`). One attempt is the task on paper,
  eight practice runs and an official score for the best of them. A language model sits it over any chat
  endpoint in plain text; a random search is the baseline.
- **Answers nobody wrote by hand** (`tests/test_fuzz.py`, `web/tests/lattice.test.ts`). Generated
  answers and outlines go through everything that reads a designer's input, on every pull request and
  in a weekly run. The first run found three answers that raised an error (two of them stopped an
  exam run), four kinds of answer that were read although they are no outline, and one that held the
  exam up for seconds. All are fixed
  ([entry 11](DECISIONS.md#11-answers-are-attacked-before-designers-arrive)).
- **A first trial.** Four language models and a random search each designed a body for the same cargo.
  All five cut the drag by 24 to 27 %. On the official judge two designs tie for first and the random
  search is third. Each had one attempt, so this ranks shapes and not yet designers.

## Numbers

Every number comes from a script in `scripts/` and is stored in `results/`.

| What | Measured | Reference or note |
|---|---|---|
| Cylinder in a channel, Re 20: drag | 5.594 | 5.57 to 5.59 (Schaefer and Turek, 1996) |
| Same case: lift | 0.0104 | 0.0104 to 0.0110 |
| Cylinder in a channel, Re 100: peak drag | 3.251 | 3.22 to 3.24 |
| Same case: peak lift | 0.992 | 0.99 to 1.01 |
| Same case: Strouhal number | 0.302 | 0.295 to 0.305 |
| Official judge against a grid twice as fine | 0.1 to 0.5 % high | six shapes; 0.4 to 1.4 % between grid positions |
| Browser solver against the Python solver | 1.5583 against 1.558 | bare cargo, single precision on WebGPU |
| Speed on a laptop graphics card (RTX 3050, 4 GB) | 746 million cell updates per second | 27 times the laptop's processor |

The two drag values sit just above their bands. The remainder is the compressibility of the method and
shrinks with the square of the wind speed; `DECISIONS.md`, entry 3, has the whole series.

    uv run python scripts/validate_referee.py a b c d e   # reference, grid, smoothness, speed, benchmark
    uv run python scripts/judge_study.py                  # grid positions, grids and wall rules
    uv run python scripts/score_trial.py                  # the first trial under the official judge
    uv run python scripts/winners_curse.py search > results/winners_curse_search.jsonl   # 2,048 practice runs
    uv run python scripts/winners_curse.py rescore < results/winners_curse_search.jsonl > results/winners_curse.json

## The first finding: where the body sits on the grid

Move a shape by a fraction of a grid cell and its drag changes. Nothing physical changed; the grid did.
At 12 cells per cargo diameter the bare cargo reads between 1.446 and 1.593 depending only on its
position, a spread of 10 %. The five designs of the first trial lay within 6 % of each other.

So a coarse judge can be beaten by a shape that suits the grid instead of the air. With curved walls
at 12 cells and one position, the jagged shape from the random search read 3.8 % too low and would have
won the trial. On a grid four times as fine it is third.

The official judge exists because of this. The trial under both judges:

| Shape | Practice | Official | Spread | Reference, 48 cells |
|---|---|---|---|---|
| Bare cargo | 1.558 | 1.519 | 0.021 | 1.511 |
| Claude Fable | 1.126 | 1.103 | 0.006 | 1.098 |
| Claude Sonnet | 1.139 | 1.104 | 0.008 | 1.101 |
| Random search | 1.157 | 1.132 | 0.015 | 1.131 |
| Claude Opus | 1.190 | 1.151 | 0.008 | 1.146 |
| Claude Haiku | 1.183 | 1.161 | 0.005 | 1.156 |

The official order is the order on the reference grid, and the first two are tied. The practice board
had places four and five the other way round. `DECISIONS.md`, entry 8, has the study behind the settings.

## The second finding: a long search did not cheat the practice judge

If a coarse judge can be fooled, a designer who tries often enough should find the shapes that fool it.
An optimiser (CMA-ES) got 2,048 practice runs to find the lowest practice drag. Its winners were then
scored officially, next to 48 of its tries that were drawn blind.

| Tries | Best practice drag | Its official drag |
|---|---|---|
| 64 | 1.141 | 1.124 |
| 512 | 1.124 | 1.108 |
| 1,024 | 1.113 | 1.098 |
| 2,048 | 1.111 | 1.093 |

The winners lose nothing under the official judge. They score 1.3 to 1.6 % lower there than in practice,
and so does the blind sample (1.8 %, standard deviation 0.7). Both judges put the blind sample in nearly
the same order (rank correlation 0.988). So the practice judge is good enough to learn from and too coarse
to settle a close race.

The table shows one more thing. The two best designs of the first trial came from language models with
eight practice runs each and scored 1.103 and 1.104. The optimiser passed them somewhere between 512 and
1,024 runs. That is one attempt on each side and has to be repeated before it counts.
`DECISIONS.md`, entry 10, has the full table and the limits.

## Run it

The judge, with [uv](https://docs.astral.sh/uv/):

    uv sync
    uv run pytest
    uv run pytest tests/test_fuzz.py --hypothesis-profile fuzz   # 10,000 generated answers per rule
    uv run python scripts/validate_referee.py a

The browser tunnel, with Node 24:

    cd web
    npm ci
    npm run dev

A score from Python:

    from tunnel_taught import judge
    from tunnel_taught.tasks import Task

    kite = [[-1.0, 0.1], [0.1, 0.45], [4.0, 0.0], [0.1, -0.45]]
    print(judge.official(Task(), [None, kite]))   # None is the bare cargo

## Read next

- [How the tunnel works](docs/how-the-tunnel-works.md): the method from the ground up, and how far
  its numbers can be trusted.
- [Decisions](DECISIONS.md): each choice, the reason, and the measurement behind it.
- [Contributing](CONTRIBUTING.md): set-up and the rules of the house.

## What comes next

Exam results with repeats and statistics over a fixed set of tasks, a small language model that is
trained with the tunnel's drag as its only reward, and an open challenge to get a shape past the judge
that only wins because of the grid. The exam's code is here. Its results and the other two are not yet.

## Licence

MIT. See [LICENSE](LICENSE).
