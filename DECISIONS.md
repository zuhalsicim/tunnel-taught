# Decisions

Each entry gives the choice, the reason, and the measurement behind it where there is one.
The numbers come from our own runs; the script that reproduces each one is named.

## 1. The judge is a flow solver, not a model

Every shape is scored by simulating the flow around it and measuring the drag.
A language model as judge can be argued with, flattered or gamed; a drag coefficient cannot.
It also makes the score a usable training reward: it is cheap, repeatable and has no labels written by hand.

## 2. Lattice Boltzmann, two relaxation times

The solver is D2Q9 lattice Boltzmann with two relaxation times and the "magic" parameter 3/16.

- One short update rule per cell, the same for every cell. The identical step runs on a graphics card,
  in a browser (WebGPU) and on a processor, so a visitor's browser and the referee compute the same thing.
- With a single relaxation time the effective position of a bounce-back wall moves when the viscosity changes.
  With two relaxation times and the parameter 3/16 a straight wall sits exactly halfway between cells for every viscosity,
  so a shape does not change size when the Reynolds number changes.

## 3. Checked against a published benchmark before any design was scored

Flow around a cylinder in a channel, Schaefer and Turek (1996), cases 2D-1 and 2D-2. The channel has solid walls
and a parabolic inlet, so the referee has a channel mode for this check; the exam tunnel is open.
Script: `python scripts/validate_referee.py e`. Numbers: `results/benchmark_channel.jsonl`.

Steady case, Re 20. Reference: drag 5.57 to 5.59, lift 0.0104 to 0.0110.

| Cells per diameter | Walls | Mean wind | Drag | Lift |
|---|---|---|---|---|
| 20 | staircase | 0.04 | 5.725 | 0.0108 |
| 20 | curved | 0.04 | 5.676 | 0.0101 |
| 40 | staircase | 0.04 | 5.697 | 0.0112 |
| 40 | curved | 0.04 | 5.660 | 0.0105 |
| 40 | curved | 0.02 | 5.607 | 0.0104 |
| 40 | curved | 0.01 | 5.594 | 0.0104 |

Shedding case, Re 100. Reference: peak drag 3.22 to 3.24, peak lift 0.99 to 1.01, Strouhal number 0.295 to 0.305.

| Cells per diameter | Walls | Mean wind | Peak drag | Peak lift | Strouhal |
|---|---|---|---|---|---|
| 20 | staircase | 0.04 | 3.398 | 1.094 | 0.299 |
| 20 | curved | 0.04 | 3.355 | 1.023 | 0.300 |
| 40 | curved | 0.04 | 3.276 | 1.008 | 0.302 |
| 40 | curved | 0.02 | 3.251 | 0.992 | 0.302 |

What the tables say:

- The shedding frequency is inside the reference band on every grid.
- Staircase walls leave the drag 2 to 2.6 % high and the peak lift 9 % high. Curved walls remove about a third
  of the drag error and most of the lift error (entry 8).
- The rest is compressibility. Lattice Boltzmann solves a slightly compressible fluid, and that error grows with
  the square of the wind speed. Halving the wind twice moves the drag from 5.660 to 5.607 to 5.594: the second
  halving removes a quarter of what the first removed, as the theory says. Continued to zero speed that gives
  5.589, the upper edge of the reference band.
- At the slowest wind the steady drag is 0.06 % above the band. In the shedding case at half speed the peak lift
  and the frequency are inside their bands and the peak drag is 0.3 % above its band.

In the benchmark this error is 1.3 % at a peak inlet speed of 0.06, which is the wind of the exam tunnel. There
it has not been measured separately. It acts on every shape, and a slower wind costs proportionally more
steps, so the exam keeps the speed and states the error.

## 4. The score is drag averaged over whole shedding periods

Behind a bluff body the wake sheds vortices and the drag oscillates. A plain time average depends on where
the averaging window happens to end. So the mean is taken over the second half of the run, and when the
lift swings by more than 0.01 the window is cut to whole periods between upward zero crossings of the lift.

## 5. The run starts from a fixed, divergence-free disturbance

A symmetric body in a symmetric start state can stay symmetric for a long time and never start shedding.
The start state therefore carries a side wind of 1 % of the wind speed that varies along the tunnel.
It is fixed, so the same shape always gets the same score. It is divergence-free on purpose: our first
disturbance was not, it sent sound waves through the tunnel and the lift signal of a streamlined body read
0.87 instead of 0.07. We stopped the trial that was running, fixed it and started again from zero.

## 6. A score from one grid is not trusted on its own

In the first trial six shapes were scored at 12 cells per cargo diameter and again at 24.
Each drag moved by 1 to 2.5 %, the top three kept their order, and places four and five swapped.
So a gap of a percent or two on the coarse grid is not a result. That observation started the study
in entry 8, and the single fine run was replaced by the official judge described there.

## 7. Single precision stores the distance from rest

On a graphics card the populations are stored as their difference from the rest state.
At low speed the populations differ from their rest values only in the fourth digit, and single precision
has seven; storing the difference keeps all seven for the part that carries the flow.
Measured: the WebGPU solver gives 1.5583 for the bare cargo where the double precision solver gives 1.558,
and 1.1582 against 1.1584 for a streamlined body.

## 8. Two judges: a quick practice run and an official score

One run of the tunnel depends on where the body happens to sit on the grid. Move a shape by a quarter of
a cell and its drag changes, although nothing physical has changed.

The study: the six shapes of the first trial (the bare cargo, four designs by language models, the best
of a random search), each at four positions on the grid, at 12, 16 and 24 cells per cargo diameter, with
both wall rules. The reference is a run at 48 cells with curved walls at two positions, which agree to
0.5 % or better. Script: `python scripts/judge_study.py`. Numbers: `results/judge_study.jsonl`.

| Cells per diameter | Walls | Spread between the four positions | Error of the four-position mean |
|---|---|---|---|
| 12 | staircase | 2.5 to 9.8 % | +1.5 to +3.2 % |
| 12 | curved | 1.2 to 11.1 % | -0.4 to +3.4 % |
| 16 | staircase | 1.5 to 8.8 % | +1.2 to +1.9 % |
| 16 | curved | 1.2 to 3.6 % | -0.2 to +1.6 % |
| 24 | staircase | 1.0 to 4.7 % | +0.6 to +1.1 % |
| 24 | curved | 0.4 to 1.4 % | +0.1 to +0.5 % |

Each range runs over the six shapes.

What the table says:

- At 12 cells one run does not measure the shape alone. The bare cargo reads between 1.446 and 1.593
  with staircase walls, depending only on its position. The five designs of the trial lay within 6 % of
  each other.
- For a ranking the error that all shapes share does not matter; the error that differs from shape to
  shape does. With 24 cells, curved walls and four positions the six errors lie within 0.4 points of each
  other. In single runs at 12 cells they lie 1.6 points apart with staircase walls and 8.7 points apart
  with curved walls.
- Curved walls do not rescue a coarse grid. At 12 cells and one position the jagged shape from the random
  search read 3.8 % too low with curved walls and would have won the trial. On the reference grid it is third.
- The position effect shrinks as the grid gets finer and shrinks faster with curved walls, which is what
  a resolution error does.

So there are two judges (`src/tunnel_taught/judge.py`):

- **Official.** 24 cells per diameter, curved walls, the mean over four grid positions. It reports the
  spread, the largest minus the smallest of the four runs, and two shapes that are closer than their spreads
  are reported as tied. It costs 32 practice runs: 8 for the grid and 4 for the positions.
- **Practice.** 12 cells, staircase walls, one position. This is exactly the tunnel of the web page, so a
  designer who searches and a visitor who draws see the same number. It is good enough to search with and
  is never used to rank.

The first trial under both judges (`python scripts/score_trial.py`, `results/trial_official.json`):

| Shape | Practice | Official | Spread | Reference, 48 cells |
|---|---|---|---|---|
| Bare cargo | 1.558 | 1.519 | 0.021 | 1.511 |
| Claude Fable | 1.126 | 1.103 | 0.006 | 1.098 |
| Claude Sonnet | 1.139 | 1.104 | 0.008 | 1.101 |
| Random search | 1.157 | 1.132 | 0.015 | 1.131 |
| Claude Opus | 1.190 | 1.151 | 0.008 | 1.146 |
| Claude Haiku | 1.183 | 1.161 | 0.005 | 1.156 |

The official order is the order on the reference grid. The first two are tied: 0.001 apart with spreads of
0.006 and 0.008. The practice board had Haiku ahead of Opus and Fable 1.2 % ahead of Sonnet, and neither
holds. Every designer had a single attempt, so this ranks six shapes and says nothing yet about the designers.

What this entry does not cover: the reference at 48 cells still carries the compressibility error of entry 3
and the effect of the neighbouring tunnels. Both act on every shape. Six shapes are also a small sample.

## 9. The exam: eight practice runs, the best one is scored officially

One attempt (`src/tunnel_taught/exam.py`): the designer reads the paper, answers with an outline, is told
the practice drag and answers again, until eight runs are used. Its outline with the lowest practice drag
is then scored by the official judge.

- Every kind of designer goes through the same function with the same paper: language models, optimisers,
  people. Nobody gets more runs or more information.
- An answer that cannot be read or that breaks a rule costs no run. The judge refuses such an outline
  before the tunnel starts, and a slip in the format should not count like a bad design. To keep an attempt
  finite there are at most twice as many answers as runs.
- The designer does not pick its final outline; the best practice run counts. The first trial worked that
  way, and it puts the weakness of the practice judge on the table: whatever a designer gains by fitting
  the coarse grid, the official score takes away again (entry 8).
- Language models answer in plain text and the exam reads the outline out of the reply. No tool-calling
  interface is needed, so any model behind a chat endpoint can sit the exam, including small ones.

Eight runs is a choice and not a measurement. It is what the first trial used, and it is few enough that a
designer has to think and cannot simply search. How the results change with the budget is still to be measured.

## 10. A long search on the practice judge did not win by the grid

Entry 8 showed that a practice score depends on where the body sits on the grid. So a designer who tries
often enough might end up with a shape that suits the grid and not the air. This was tested before the
exam was opened to designers that search.

`scripts/winners_curse.py` lets an optimiser (CMA-ES, 64 shapes per generation, 32 generations) look for
the lowest practice drag in the twelve-parameter shape family of `shapes.py`: 2,048 practice runs. Its best
shape after 64, 128 and so on up to 2,048 tries was then scored by the official judge. For comparison, 48 of
the 2,048 tries were drawn without looking at their score and scored the same way.

| Tries | Best practice drag | Its official drag | Spread | Official against practice | Practice drag at the four positions |
|---|---|---|---|---|---|
| 64 | 1.141 | 1.124 | 0.010 | -1.5 % | 1.080 to 1.149 |
| 128 | 1.131 | 1.116 | 0.007 | -1.3 % | 1.081 to 1.137 |
| 256 | 1.130 | 1.112 | 0.009 | -1.6 % | 1.093 to 1.137 |
| 512 | 1.124 | 1.108 | 0.013 | -1.4 % | 1.086 to 1.132 |
| 1,024 | 1.113 | 1.098 | 0.010 | -1.4 % | 1.082 to 1.118 |
| 2,048 | 1.111 | 1.093 | 0.008 | -1.6 % | 1.079 to 1.117 |
| 48 drawn blind | | 1.095 to 1.622 | | -1.8 % on average, standard deviation 0.7 | |

- A search that fits the grid would give winners that look better on the practice judge than they are,
  compared with shapes nobody selected. That did not happen. The winners score 1.3 to 1.6 % lower
  officially than in practice, the blind sample 1.8 % lower with a standard deviation of 0.7. The gap
  of 0.2 to 0.5 points lies the way a fitted winner would show, but it is inside the scatter of single
  shapes. The practice judge reads every shape a little high, selected or not.
- Over the blind sample the practice judge and the official judge put the shapes in nearly the same order
  (rank correlation 0.988 over 48 shapes with official drag from 1.09 to 1.62).
- Close races stay out of reach of the practice judge. The last column is the same winner on the practice
  grid at the four positions: 3 to 6 % apart. The official spread of these shapes is about 1 %.
- The search needed about 1,000 practice runs to pass the two best designs of the first trial, which had
  eight runs each (1.103 and 1.104 officially; the search stood at 1.108 after 512 tries and at 1.098 after
  1,024).

What this entry does not cover: it is one optimiser with one seed, and the trial designs had one attempt
each, so the last point is an observation and the exam has to repeat it. The shape family is smooth by
construction. A designer that sets single vertices can build steps the size of a grid cell, which this
family cannot, and the jagged shape of entry 8 came from exactly such a designer. Whether the judge can be
beaten that way is the question of the open challenge.

## 11. Answers are attacked before designers arrive

The exam reads text that models and strangers write. The code that reads it was therefore given
generated answers before the first board was published: `tests/test_fuzz.py` with Hypothesis for the
judge, `web/tests/lattice.test.ts` with fast-check for the browser. Each test states a rule in words,
for example "an outline is read exactly when every point is a list of two JSON numbers that a float can
hold", and checks the code against the rule and not against itself.

Four of the eight properties on the judge's side failed on the first run. The answers behind the
failures, measured against the code before and after:

| Answer | Before | Now |
|---|---|---|
| A point written as an object, `{"x": 0, "y": 1}` | KeyError: the attempt was booked as a failure of the endpoint | refused, costs no run |
| An integer of 400 digits as a coordinate | OverflowError: the exam run stopped | refused |
| `true` and `false` as coordinates | read as 1 and 0 | refused |
| Numbers in quotes, `["0", "1"]` | read as numbers | refused |
| A point written as a string of two digits, `"10"` | read as the point (1, 0) | refused |
| Three numbers per point | the third dropped without a word | refused |
| Braces nested 8,000 deep (80,000 characters) | refused after 3.0 s | refused after 0.2 s |
| Braces nested 32,000 deep | RecursionError: the exam run stopped | refused after 0.2 s |

What was chosen:

- **One rule for a point.** A list of two JSON numbers that a float can hold. `geometry.is_point` is the
  only place that says so, and the parser and the rule check both ask it. Reading leniently (numbers in
  quotes, a third coordinate dropped) had helped no designer: all 277 answers recorded in the first
  sitting are read exactly as before. It only left open what the exam accepts.
- **Only the last 20,000 characters of an answer are read.** Designers put prose around their JSON, so
  the parser tries every opening brace as the start of the answer, and a hostile answer costs time with
  the square of its length. The limit caps that at under a second for the worst answer found, the four
  characters `{"":` repeated (0.7 to 0.9 s on a laptop). The longest real answer so far had 3,683
  characters, and an outline of 64 points needs about 3,000.
- **Warnings count.** The generated outlines raised two overflow warnings from numpy in the geometry, for
  edges that are level to within about 1e-306. Both were followed by hand: the positions concerned are
  thrown out by the test next to the division, so the masks were right. The code now says so where it
  happens, and the fuzz tests treat any numpy warning as a failure.
- **Fuzzing runs twice.** On every pull request with the same generated answers each time, so a red
  check comes from the change under review. Once a week (`.github/workflows/fuzz.yml`) with new ones:
  10,000 per property on the judge's side and 5,000 per property in the browser.

After the fixes, 70,040 generated answers and outlines went through the judge's side and 15,000 outlines
through the browser's rasteriser on a laptop without a failure. The browser side had none to begin with.
Two of the tests work out "inside" a second way, as left of every edge of a convex outline, and agree
with both rasterisers on every cell whose centre is not on an edge. Moving the edge test by 0.02
diameters in either rasteriser makes its test fail.

What this does not cover: the solver only ever gets outlines the rules allow, and what it makes of them
is tested for form (a mask that still holds the cargo, a wall distance on every link into the body and
on no other), not for physics. An allowed outline with a score it has not earned is a break-in and not a
bug, and there is an issue form for it. And generated answers are not a proof. The rules hold for the
answers that were tried.

## 12. The first sitting, and what three attempts can say

On 5 and 6 December 2026 thirteen designers sat the exam of entry 9 on its first task: one round cargo,
Reynolds number 100, no limit on length or area. Every attempt is one line in `results/exam/`, with each
answer as it was written and each line the exam said back. `scripts/exam_board.py` builds the board from
those files and from nothing else.

The table is the board as it stood when this entry was written, at 43 lines, with five last digits put
right since. [Entry 13](#13-the-rows-that-came-after-the-first-board) has those, what came after, and the
README the board of today.

| Designer | Attempts scored | Best | Median | Worst | Drag removed | First run to best run | Refused answers | Minutes |
|---|---|---|---|---|---|---|---|---|
| claude-fable | 3 of 3 | 1.103 | 1.104 | 1.106 | 27 % | 1.16 to 1.13 | 0.0 | 26 |
| claude-opus | 3 of 3 | 1.134 | 1.146 | 1.182 | 25 % | 1.26 to 1.17 | 0.0 | 4 |
| gemini-3.8-flash | 2 of 2, 4 lost | 1.150 | 1.158 | 1.165 | 24 % | 1.28 to 1.19 | 0.0 | 6 |
| command-a-plus | 2 of 2 | 1.139 | 1.169 | 1.199 | 23 % | 1.46 to 1.19 | 0.0 | 31 |
| claude-sonnet | 3 of 3 | 1.178 | 1.184 | 1.195 | 22 % | 1.31 to 1.20 | 0.0 | 4 |
| deepseek-v4-pro | 1 of 1 | 1.185 | 1.185 | 1.185 | 22 % | 1.74 to 1.22 | 0.0 | 64 |
| claude-haiku | 3 of 3 | 1.156 | 1.186 | 1.212 | 22 % | 1.61 to 1.23 | 0.0 | 4 |
| random-search | 10 of 10 | 1.154 | 1.236 | 1.403 | 19 % | 1.76 to 1.26 | 5.5 | 1 |
| nemotron-3-ultra | 2 of 2 | 1.199 | 1.298 | 1.397 | 15 % | 1.35 to 1.30 | 0.5 | 42 |
| gpt-oss-120b | 3 of 3 | 1.216 | 1.342 | 1.359 | 12 % | 1.79 to 1.31 | 2.0 | 4 |
| mistral-small-3.1 | 3 of 3 | 1.247 | 1.394 | 1.422 | 8 % | 2.49 to 1.40 | 0.0 | 1 |
| llama-4-scout | 1 of 1 | 1.519 | 1.519 | 1.519 | 0 % | 2.06 to 1.56 | 2.0 | 4 |
| llama-3.3-70b | 3 of 3 | 1.454 | 3.138 | 8.862 | -107 % | 3.09 to 3.07 | 4.7 | 2 |

Best, median and worst are official drags of whole attempts; the bare cargo has 1.519. "Drag removed" is the
median share of that drag a design took away. "First run to best run" are practice drags, medians over the
attempts: the first answer that got a run, made before any drag had come back, and the best run of the
attempt. In 10 of the 39 attempts that first run came after one or more refused answers, so after a
refusal's text though not after a number. An attempt has eight runs unless more than eight of its sixteen
answers are refused: one attempt, the third of Llama 3.3 70B, ended with six. "Refused answers" is how many
answers per attempt got no run. "Minutes" is the median time of an attempt by the clock, thinking and
tunnel together.

The designers came by three routes, and the routes are not equal:

- **Blind search** (`designers.random_search`) draws every outline by chance from the shape family of
  `shapes.py` and never reads the feedback. It is blind to its results and not to aerodynamics: every draw
  is a smooth body with a nose and a tail. Attempt k uses seed k.
- **Hosted models** over a chat endpoint: the paper as the only message, then the model's own answers and
  the exam's feedback in turn. No system prompt, no tools, the provider's default sampling. Gemini 3.8 Flash
  from Google, Command A+ from Cohere, Nemotron 3 Ultra from NVIDIA, DeepSeek V4 Pro through the Hugging
  Face router, and gpt-oss-120b, Llama 3.3 70B, Llama 4 Scout and Mistral Small 3.1 from Cloudflare Workers
  AI. The exact model names are in `scripts/run_exam.py`.
- **The desk** (`designers.desk`): the four Claude models sat as agents that read question files and write
  answer files, with the brief in `docs/desk-brief.md`. An agent works inside a harness with a system prompt
  of its own and may think between answers for as long as it likes. The brief forbids everything but its own
  reasoning, and that is kept on trust. What was checked: every attempt was started once and is in the file,
  and each used 9 or 10 shell commands for its 8 answers, where 9 is the least that works.

What the sitting shows:

- **One designer repeats itself.** Claude Fable scored 1.1035, 1.1038 and 1.1057: 0.002 apart, and below
  every attempt of every other designer (the next best single attempt is 1.134). The optimiser of entry 10
  stood at 1.108 after 512 practice runs and at 1.098 after 1,024. Fable had eight per attempt.
- **One attempt was no basis for a rank.** In the trial Claude Sonnet reached 1.104 and looked tied for
  first. Its three attempts at the desk gave 1.178, 1.184 and 1.195. The trial was run by hand before the
  exam was code, so the two are not the same experiment, but the point of entry 10 stands: a single attempt
  ranks a shape.
- **Blind search is in the middle of the board, and its tail is long.** Seven designers have every attempt
  below its median of 1.236: Claude Fable, Claude Opus, Gemini 3.8 Flash, Command A+, Claude Sonnet,
  DeepSeek V4 Pro and Claude Haiku. Five have their median above it. But its ten attempts run from 1.154 to
  1.403, and its better ones beat the worst attempt of Claude Opus in 3 of 10 cases, of Claude Sonnet in 3
  and of Claude Haiku in 4. From second place down to blind search the ranges of neighbouring rows overlap,
  so with three attempts or fewer that part of the order is not settled.
- **What the eight runs were worth.** Every model improved on its first answer in every attempt, Llama 3.3
  70B in its first by next to nothing (3.09 to 3.07). Claude Fable had little to gain: its first answers
  (1.13 to 1.19 in practice) were already where the best runs of the next rows ended. Mistral Small 3.1
  gained the most, from first bodies worse than the bare cargo (2.49 in the median) to 1.40. Blind search
  goes from 1.76 to 1.26 without reading a word, because the best of eight draws beats the first. So this
  column needs that row next to it.
- **Some designers made things worse.** Llama 3.3 70B ended two of three attempts on slabs along the whole
  build box, with twice and almost six times the drag of the bare cargo (3.14 and 8.86). The best outline of
  Llama 4 Scout was a line on the axis without area, so its body is the cargo and its score 1.519. All four
  models served by Cloudflare have their median behind blind search. They were called on a free tier with
  default sampling and no system prompt, and one is a reduced copy by its name (`fp8-fast`), so this is a
  statement about these four as served.
- **The two judges agree as before.** The official drag of an attempt's best outline is 1.8 % below its
  practice drag in the median, close to the 1.3 to 1.8 % of entry 10. Ten attempts scored higher officially
  than in practice, nine of them from the rows below blind search.

The sitting also found three places where the judge itself is weak. None of them decides a place on this
board, and all three go on the list for the open challenge:

- **Tall bodies get no number.** 77 of the 388 answers were refused because the practice run blew up, 55 of
  them from blind search. It goes with height. No outline under 2.0 cargo diameters tall failed (277 runs),
  35 of 61 between 2.0 and 2.8 did, and 42 of 49 above that, in a tunnel 10 high. Such bodies would score
  badly, so the refusal works as a free warning, and blind search had 5.5 of its tallest draws per attempt
  filtered away at no cost. But a tall body gets no number, and nothing tells the designer why. One more
  answer was refused for the number of its points; none was unreadable.
- **A body that fills the build box.** The last attempt of Llama 3.3 70B ended on an outline that crosses
  itself and spans the whole box, 12 long and 4 tall. Its practice run stayed stable at 5.03. The official
  judge gave 8.86 with a spread of 3.60 between its four grid positions. For such a body neither number
  means much.
- **Long bodies.** Five attempts with bodies 7.5 to 12 long have an official spread of 0.04 to 0.06, against
  a median of 0.009 over the sitting. Whether the length is the reason has not been checked.

What the sitting does not show:

- It is one task. A rank of designers needs the fixed set of tasks; this is a rank on one tunnel.
- Three attempts or fewer per designer, ten for blind search. The table gives best, median and worst because
  that is all such a sample carries. There are no confidence intervals and no significance tests.
- The number of attempts is uneven, and nothing but free allowances and speed decided it. Command A+ needed
  30 minutes per attempt, Nemotron 3 Ultra 33 and 52, DeepSeek V4 Pro 64. Their remaining attempts were
  still running when this was written and are added as they finish. Gemini's endpoint answered "too many
  requests" or "service unavailable" in four of six attempts.
- The routes differ, as described above. A desk agent with time to think and a chat model answering in one
  go are not the same test, so a row says how a model did by its route.
- Hosted models change. The names are what the endpoints served on those two days.
- The parser was made stricter while the sitting ran (entry 11). All 388 recorded answers were read again by
  the parser as it is now, and each gives the same outline as on the day.
- Cost was not recorded, only time.

What was chosen:

- **A lost attempt is no attempt.** When the endpoint fails before the attempt is over, the line in the file
  says so and the board counts it as lost, not as a bad score. Four attempts were lost, all of Gemini 3.8
  Flash. For an endpoint this is fair. At the desk a contestant could bring an early end about, by putting
  a file in the exam's way for example, so a desk's lost lines are reported with its scores. In this
  sitting there are none: all twelve desk folders hold eight questions, eight answers and a result.
- **The board is ordered by the median.** The best of n attempts gets better with n alone, and the designers
  did not all have the same n.
- **Lines are added, never replaced.** `--first` continues the numbering of a file. Every attempt that was
  started is in the files; none was run again to get a better one.
- **The text a designer reads does not change within a sitting.** Two things in it should change and wait
  for the next one: the refusal line lacks a full stop before "That cost no run", and the paper speaks only
  of answers that break a rule, although a run can also fail and cost nothing.

## 13. The rows that came after the first board

Entry 12 was written at 43 lines. On the morning of 6 December the files held 59: the attempts that were
still running, three more tries for Gemini 3.8 Flash, and two new names. No line was changed or taken away.
The table of entry 12 stays the board of that hour. The board of today is in the README and in
`results/exam_board.json`.

| Designer | Lines added | What they hold |
|---|---|---|
| command-a-plus | attempts 0 to 2 | 1.116, 1.177 and 1.138 |
| deepseek-v4-pro | attempt 1 | 1.192, after 90 minutes |
| nemotron-3-ultra | attempt 2 | 1.278 |
| gemini-3.8-flash | attempts 6 to 8 | lost, "too many requests" each time |
| llama-4-scout | attempts 1 and 2 | lost, "too many requests" |
| gpt-oss-120b-cerebras | attempts 0 to 2 | 1.204, 1.207 and 1.288 |
| qwen-3.8-27b | attempts 0 to 2 | lost, see below |

The sitting now has 59 lines: 47 scored attempts and 12 lost ones, 455 answers, 374 practice runs, 79
answers refused because the run blew up and 2 for a rule. In 11 of the 47 attempts the first run came
after a refused answer.

What moved:

- **Command A+ is second, where it was fourth.** With five attempts its median is 1.139; with two it was
  1.169. Entry 12 said that from second place down the order was not settled with three attempts or fewer,
  and three more attempts moved one row by two places. Its best attempt, 1.116, is now the best of anybody
  but Claude Fable, whose worst is 1.106: every attempt of Fable is still below every attempt of everybody
  else.
- **Blind search is ninth of fourteen.** The same seven designers have every attempt below its median of
  1.236. Its better attempts beat the worst attempt of Command A+ in 4 of 10 cases, of DeepSeek V4 Pro in
  3, and of Gemini 3.8 Flash in 1.
- **Two rows rest on little.** Gemini 3.8 Flash lost seven of nine attempts and Llama 4 Scout two of three,
  all to the limits of a free allowance. Their rows are two attempts and one.

What is new:

- **The same open model from two hosts.** gpt-oss-120b scored 1.216, 1.342 and 1.359 from Cloudflare
  Workers AI and 1.204, 1.207 and 1.288 from Cerebras. The medians are 1.342 and 1.207, one row behind
  blind search and one in front of it. Both got the same paper with no system prompt and the host's own
  sampling. The two ranges overlap, and three attempts a side prove nothing. But a host decides how the
  weights are stored, how answers are sampled and how the paper is wrapped before the model sees it, and
  the exam controls none of that. So a row on this board is a model as one host served it, and the row's
  name says which.
- **One model never answered.** Qwen 3.8 27B at Cerebras used its whole answer length, 40,960 tokens, on
  thinking about the 768 characters of the paper, and stopped. With a limit of 16,384 it did the same. A
  hosted model is listed for further attempts only if it answers the paper within two minutes, so it is
  not in `scripts/run_exam.py`. Its three lines stay in the files, as every started attempt does.
- **The exam took that silence for a broken line.** A reply without content raised an error in the exam
  itself, and all three attempts ended as lost before an answer was read. That was wrong: a model that
  says nothing has given no answer. The exam now reads such a reply as an empty answer, which is refused
  and costs no run (`designers.chat_model`, with a test). The three lines are counted as lost because
  that is what the exam did with them on the day.
- **Five last digits of the first table were wrong.** `scripts/exam_board.py` rounded every number to four
  decimals for the file and the table then rounded those to three. A median of 1.184453 became 1.1845 and
  then 1.185. It was found when a best score of 1.11551 came out as 1.115. In the table of entry 12 and in
  the README five digits were off by 0.001: the medians of Gemini 3.8 Flash (1.158, not 1.157), Claude
  Sonnet (1.184, not 1.185) and Mistral Small 3.1 (1.394, not 1.395), the best attempt of Claude Haiku
  (1.156, not 1.157) and the best practice run of Claude Sonnet (1.20, not 1.21). No place on the board
  depends on them. They are put right in both tables, the table is now made from the full numbers, and
  the file keeps six decimals so that the page cannot repeat the fault.

## 14. A fourth route: the chat window of a provider

Entry 12 named three routes into the exam. Some models are sold as an app before a key for them costs
nothing, so on 6 December a fourth route was tried: the chat window of the provider's own app. One
designer came through it: Grok 4.7 in the setting that the German app calls "Schwer", heavy. A second,
the Gemini app, did not finish an attempt. The same morning Gemini 4 Hydrogen sat by the second route,
over Google's chat endpoint.

**How the route works.** The exam runs with `--desk`, as for the agents of entry 12: each question is a
file and the exam waits for the answer file. A courier, an agent with a browser, pastes the question into
the chat window, waits for the reply and writes it into the answer file. It adds nothing and changes
nothing, and after each paste it compared the question with what the window showed. Every attempt is a
private chat of its own, so no attempt can see another.

**What this route cannot hold still.** The other three can.

- The app puts instructions of its own in front of the paper, and nobody outside can read them.
- The app decides what the model may use. The picker describes this setting as a team of experts, and
  every reply was worked out by several agents. The window showed a web search on the first reply of
  each attempt, with 68 to 119 sources listed under it, and commands being run on two or three of the
  eight replies. The outlines came back with every coordinate to four decimals along a curve, as computed
  numbers do. The hosted models of entry 12 had no tools, and the agents at the desk were forbidden to
  calculate.
- This repository is public, and so is the page with the board. A search could have found every outline
  in `results/exam/`. The courier saw two of the search queries, both about shapes of low drag in
  general (one read "shape optimization drag Re=100 polygon vertices"), and nothing on the screen named
  this repository or its page. The lists of sources were not opened and the private chats are gone, so
  what was read can no longer be checked. The scores do not look like a copy: the best outline on file
  has 1.103, and the best of Grok's three has 1.152.
- The row's name is the label of the picker, read off the screen. No API confirms it as a model name.

So this row is a product as its maker ships it, with whatever it brings along, and its name says which
route it took: `grok-4.7-heavy-chat`. Its minutes are the courier's more than its own: the app thought
for one to two minutes about the first reply of an attempt and for 9 to 36 seconds about each later one.

| Designer | Lines added | What they hold |
|---|---|---|
| grok-4.7-heavy-chat | attempts 0 to 2 | 1.152, 1.173 and 1.282, ten to twelve minutes each by the clock |
| gemini-4-hydrogen | attempts 0 to 2 | 1.159 after 28 minutes, then two lost, "too many requests" |
| gemini-4-carbon-chat | attempt 0 | lost: one run, one refusal, then stopped by hand |

The sitting now has 66 lines: 51 scored attempts and 15 lost ones, 487 answers, 406 practice runs, 79
answers refused because the run blew up and 2 for a rule. The board of today is in the README and in
`results/exam_board.json`.

What the new rows show:

- **Tools did not put Grok in front.** Its median is 1.173, sixth of sixteen. The five designers above it
  could neither search nor calculate: Claude Fable and Claude Opus at the desk, Command A+ and the two
  Gemini models over an endpoint. Its third attempt, 1.282, is worse than the median of the blind search,
  1.236. Three attempts, so its place is as loose as its neighbours'.
- **Gemini 4 Hydrogen has one attempt, and one attempt ranks a shape.** Its 1.159 stands fifth, between
  Gemini 3.8 Flash and Grok. Entry 12 is about what that is worth. Before the sitting it had answered
  the paper in 120 seconds. The rule of entry 13 says "within two minutes", and 120 seconds is on that
  line and not inside it. It was listed, and here is where that is written down.
- **The blind search is eleventh of sixteen.** Eight designers have every attempt below its median, one
  of them, Gemini 4 Hydrogen, with its single attempt.

**The Gemini app did not finish an attempt.** In its setting "4 Carbon" the first try at the paper ended
after about fourteen minutes with "An error occurred". The second try answered after about ten minutes
with an outline of 64 points, which the practice tunnel measured at 1.210. The next message held nothing
but that drag, the area, the length and "Runs left: 7". The app replied that the request "would go
against my guidelines". The exam refused that reply, as it refuses every reply without an outline, and
the app gave no reply to the question after it within eight minutes. There the sitting was stopped,
with one of the attempt's eight runs used, so the attempt has no score. It is a lost attempt, and like
every attempt that was started it is in the files: `gemini-4-carbon-chat.jsonl` holds it, with both
replies under `unfinished`. The exam was stopped by hand before it could write that line, so the line
was written afterwards from the desk's files: the two replies as they stand there, and the practice run
of the first measured again, which gave the 1.2098 the app had been told. Every web tool was switched
off in the app's menu, and the window still showed a web search while it worked on the paper.

**Answers of a lost attempt were not kept.** Gemini 4 Hydrogen had given four answers in its second
attempt and one in its third when the endpoint refused the next request. The exam wrote the turns of an
attempt only when the attempt ended, so those five answers are in no file. What they scored in practice
is known from the run's log (1.215, 1.287, 1.261 and 1.190, then 1.228), the outlines are gone. Entry 12
says that every answer is kept as it was written, and for an attempt that broke off this was not true.
From this entry on, a line without a score keeps what was answered before the break under `unfinished`
(`exam.sit`, `scripts/run_exam.py`, with a test). It stays a lost attempt: the board counts an attempt
only if it reached its end.

## 15. A fifth route: sat on Kaggle, scored at home

Kaggle Benchmarks lends a task notebook about forty hosted models through a proxy of its own, inside a
free allowance of ten dollars a day. Among them are models that the routes so far reach only for money
or only inside an app: the GPT-6 line, Claude over an endpoint, Gemini 4 Argon and Neon, Grok 4.7
without its app. The notebook has four processor cores and no graphics card.

**Why an attempt has two halves now.** A practice run takes about 95 seconds on those cores, against one
second on the laptop's card. Eight of them still fit into a quarter of an hour. The official judge does
not fit: a finer grid, curved walls and four positions of the body, which on those cores would be most
of an hour for one score (reckoned from the size of the grid, not tried). So `exam.sit` was split.
`exam.practise` is the half the designer takes part in: the paper, the answers, the practice runs and
what the designer is told about each. `exam.score` takes the best practice run to the official judge.
`sit` is the two in a row and gives the same lines as before. On Kaggle only the first half runs
(`kaggle/attempt.py`); the second runs at home (`scripts/score_exam.py`).

**The rule between the halves.** The official score of an attempt sat elsewhere would rest on practice
runs that this repository's referee never saw. So before it scores, home runs the practice half again
from the replies alone (`exam.replay`) and compares what it would have told the designer with what the
other machine did tell it, word for word and answer by answer: "Drag 1.2098, area 1.621, length 3.10.
Runs left: 7.", or a refusal and its reason. The feedback is all a designer learns in the exam. If one
word of it differs, the designer sat another exam than the one home would score, and the attempt is a
lost attempt: its line says where the machines differ and keeps the turns as they were sat. Each answer
is confirmed before the next reply is played, because a difference can change how many answers an
attempt takes. The replay runs on a processor, as the sitting did. The reason for that came with the
first run and is told below.

**What was measured before any model sat.** Three outlines of the trial went through the practice judge
on Kaggle's cores and on the laptop's card: the bare cargo, Claude Fable's and Claude Opus's. Both
machines gave 1.557963, 1.126048 and 1.189537, the same to the sixth decimal, with Python 3.12 and
numpy 2.5.3 there and Python 3.15 and numpy 2.5.5 here. A run took 95 to 101 seconds there and about one
second here. Then a whole attempt was sat on the laptop's processor by a stand-in for a model, which
answers with outlines of the trial and once with a sentence, and was run again on the card: nine
answers, nine times the same feedback, and a score.

**What the first run showed.** Four small models sat one attempt each on 6 December, in a version of the
notebook that Kaggle's command line had pushed. The four attempts cost 14 cents of the allowance.

| Row | Practice half on Kaggle | At home |
|---|---|---|
| gemini-3.8-flash-kaggle | 8 runs, best 1.168, 3 minutes of thinking | confirmed, official 1.141 |
| gemma-4-31b-kaggle | 8 runs, best 1.329, 18 minutes | confirmed, official 1.296 |
| gpt-oss-120b-kaggle | 8 runs, best 1.330, half a minute | confirmed, official 1.316 |
| gpt-5.4-nano-2026-03-17-kaggle | 16 answers and no run: 15 outlines as large as the build box made the flow unstable, 1 was larger | confirmed, no score |

The replay first ran on the laptop's card, and the card turned Gemma's attempt away. Its seventh answer
had been told a drag of 1.3954, and the card said 1.3953. That was no rounding at an edge. Kaggle's
processor had measured 1.395403 and the card measured 1.395340, apart by 0.00006. Of the 24 practice
runs of this sitting, 22 differ between processor and card by less than a millionth, one by 0.000007,
and this one. The three outlines measured before the sitting were all of the first kind.

So the laptop's processor ran three of Gemma's outlines, the two that differ and one that does not. It
gave Kaggle's numbers to the ninth decimal each time (1.395403131, 1.486650146, 1.448762851), under
another operating system, another Python and another numpy. The card gave its own number twice over.
The difference is between a processor and a graphics card, not between Kaggle and home, and it is not
noise. Where it comes from is told below, under the fifth decimal. In the replay that followed, the
laptop's processor measured all 24 practice runs of the sitting as Kaggle's had, to the last digit of
the number (`sat.drags` next to the turns of each line).

The replay therefore runs on the device the attempt was sat on, which the line names, and the rule
stays word for word. On the laptop's processor a practice run takes about a minute, and an outline
that makes the flow unstable costs a run as well. Confirming an attempt of eight runs takes eight
minutes, and the attempt without a score took longest, with fifteen such outlines. So
`scripts/score_exam.py` runs the replays of a file side by side, one core each, and the official
scores after them one at a time. Side by side on the laptop's card, three official scores had taken
168 seconds each. One after another they took 62, 31 and 32, and those seconds are part of a line.

The official score is measured on the card, as on every other route. What this route's designer
practised against is a processor's tunnel, whose drag can differ from the card's in the fifth decimal.
The official judge's own spread between grid positions was 0.004 to 0.014 for these three rows, sixty
to two hundred times that.

The rows say little yet. Gemini 3.8 Flash came in third of nineteen with its one attempt on Kaggle,
1.141, and had 1.150 and 1.165 at its maker's endpoint. gpt-oss-120b now has three hosts and three
levels: a median of 1.207, a median of 1.342, and 1.316 in its one attempt here. One attempt ranks a
shape and not a designer (entry 12). With these four lines the sitting has 70: 54 scored attempts,
one that ended without a valid outline and 15 lost ones.

**Where the fifth decimal comes from.** All 24 runs of the first sitting shed vortices, with a lift that
swings by 0.03 to 0.39, so shedding alone does not tell the two kinds of outline apart. For a wake that
sheds, the mean drag is taken over whole shedding periods of the run's second half: from the first step
at which the lift crosses its mean upwards to the last (`tunnel.window`). `scripts/device_study.py` runs
three of Gemma's outlines again on both devices in the practice judge's settings, keeps the drag and the
lift of every step, and averages each device's drag history over each device's window
(`results/device_study.jsonl`).

On the seventh outline both windows begin at step 16,075. On the card the lift's last upward crossing
falls between steps 31,907 and 31,908, and on the processor one step later: at step 31,908 the lift
stands 0.000005 above its mean on the card and 0.0000075 below it on the processor. The processor's mean
therefore covers one step more.

| Drag history of | Over the card's window | Over the processor's window |
|---|---|---|
| the card | 1.395339595 | 1.395403050 |
| the processor | 1.395339673 | 1.395403131 |

The window makes the whole difference of 0.00006. The two flows differ by less than a ten-millionth in
the mean. The drag of a single step is far from the mean in this tunnel: over the window it runs from
-1.76 to 4.41, and the step that only the processor counts has 2.40. One step of 2.40 among 15,833 moves
a mean of 1.395 by 0.00006. The third outline is the other case. Both devices cut the same window, and
the 0.000007 between them comes from the flows, whose drag differs by up to 0.001 at single steps of
the second half. On the first outline the windows are the same as well, and the means agree to the
seventh decimal although the drag of single steps differs by up to 0.0002.

So the rule that makes the mean independent of where the run stops has an edge of its own. When a
crossing falls close to a step, a difference of 0.00001 in the lift of that step moves the mean drag by
six times as much. That belongs to the rule and to neither device, and a window whose ends are placed
between steps by interpolation would not have it. The rule stays as it is. Every score on the board was
measured with it. A shift of one step can move the mean by no more than that step's distance from the
mean divided by the length of the window, 0.0002 for this outline. And the official judge's spread
between grid positions is 0.0035 to 0.014 for the rows of this route, seventeen to seventy times that.

**What the second run showed.** Four large models sat one attempt each on the same day: Grok 4.7,
GPT-6.2 Sol, Gemini 4 Argon and Claude Opus 5.5. The proxy counted 1.38 dollars against the allowance,
1.08 of them for Grok.

| Row | Practice half on Kaggle | At home |
|---|---|---|
| grok-4.7-kaggle | 8 runs from 1.142 to 1.518, 22 minutes of thinking | confirmed, official 1.115 |
| gpt-6.2-sol-kaggle | 8 runs from 1.168 to 1.265, 68 seconds | confirmed, official 1.136 |
| gemini-4-argon-kaggle | 8 runs from 1.185 to 1.253, 132 seconds | confirmed, official 1.155 |
| claude-opus-5-5-kaggle | 8 runs from 1.230 to 1.276, 73 seconds | confirmed, official 1.205 |

The laptop's processor measured all 32 practice runs as Kaggle's had, to the last digit, as it had the
24 of the first run.

- **Grok 4.7 stood second of twenty-three.** Only the three attempts of Claude Fable were below its
  1.115. In its maker's app, with tools (entry 14), the same model has a median of 1.173 and no attempt
  below 1.152. Here the request names no tools, and what Kaggle's proxy adds is not visible (see below).
  It thought nineteen times as long as GPT-6.2 Sol and tried the widest range of shapes: two of its eight
  runs were worse than its first by 0.2 and 0.3.
- **Claude Opus 5.5 stood fourteenth with 1.205**, and Claude Opus at the desk has a median of 1.146.
  All eight of its runs lie between 1.230 and 1.276. The two rows differ in more than the route: the
  desk gives time to think between answers, and its lines name the model without a version.
- **GPT-6.2 Sol and Gemini 4 Argon stood third and seventh**, each after about a minute or two of
  thinking.

Second place rested on a single attempt then, and one attempt ranks a shape and not a designer
(entry 12). With these four lines the sitting had 74: 58 scored attempts, one that ended without a valid
outline and 15 lost ones.

**What the third run showed.** The same four models sat two more attempts each, from `main` at dc80a6f.
The proxy counted 2.50 dollars against the allowance, 1.92 of them for Grok. The laptop's processor
measured all 64 practice runs as Kaggle's had, to the last digit. Over the three runs that is 120 of 120.

| Row | First attempt | The next two | Median and place |
|---|---|---|---|
| grok-4.7-kaggle | 1.115 | 1.320, 1.169 | 1.169, ninth (had been second) |
| gpt-6.2-sol-kaggle | 1.136 | 1.167, 1.161 | 1.161, eighth (had been third) |
| gemini-4-argon-kaggle | 1.155 | 1.159, 1.111 | 1.155, fifth (had been seventh) |
| claude-opus-5-5-kaggle | 1.205 | 1.199, 1.196 | 1.199, fourteenth (as before) |

- **The one attempt had ranked a shape.** Grok's first attempt put its row second. With three it is
  ninth, one place above the same model in its maker's app: a median of 1.169 here and 1.173 there.
  GPT-6.2 Sol went from third to eighth. Entry 12 said this of Claude Sonnet after the trial. It holds
  as well for a model that thinks a quarter of an hour and more in an attempt.
- **Grok's second attempt met the long bodies of entry 12.** Its best practice run was a body 9.5 long
  with a practice drag of 1.247. The official judge gave 1.320, with a spread of 0.069 between the four
  grid positions, against a median spread of 0.009 over the sitting. The practice judge, with its one
  grid position, had made that body look better by 0.07. Of the 66 scored attempts, 12 score higher
  officially than in practice, and only the body of Llama 3.3 70B that fills the build box loses more.
- **Gemini 4 Argon has the best single attempt outside Claude Fable's row**, 1.111 in its third. Its
  median did not move.
- **Claude Opus 5.5 gave 1.205, 1.199 and 1.196.** Among the rows with three attempts or more, only
  Claude Fable's lies closer together. All three are behind all three attempts of Claude Opus at the
  desk, which run from 1.134 to 1.182.

With these eight lines the sitting has 82: 66 scored attempts, one that ended without a valid outline
and 15 lost ones.

**Two graphics cards agree.** On the same day a Tesla T4 on Kaggle ran the six official scores of the
first trial again (`kaggle/second_card.py`, `results/referee_t4.jsonl`). The drag, the spread and the
four grid positions of each shape make 36 numbers, and at the four decimals on record none differs from
what the laptop's RTX 3050 had measured. For these six shapes the official score does not depend on
which of the two cards measures it. The half of an attempt that depends on the device is the practice
half, and the replay keeps that half on the device it was sat on. The T4 does 2,455 million cell updates
a second in batches of sixteen, 3.3 times the laptop's card. The run came from a script that did not
print its commit yet, so the first line of the file is read from the clone in the run's output.

**What this route does not hold still.**

- Kaggle's client builds the request, and what its proxy adds on the way is not visible from the
  notebook. The second route sends the name of the model and the messages, and nothing else.
- The call asks for temperature 1 and for a seed, the number of the attempt, so that three attempts are
  three draws. The client leaves either one out for a model that does not take it. The second route
  sends neither and gets the provider's default.
- The conversation is kept by Kaggle's client (`kbench.chats`), not by this repository's code. The exam
  sees every reply and writes it down as it came.
- "Minutes" on the board is the model's thinking on Kaggle and the official runs at home. The practice
  runs are in no column: 95 seconds each on Kaggle and a minute each in the replay are the machines'
  time, not the designer's.
- A row's name is Kaggle's name for the model with `-kaggle` behind it, and the full name is in the
  line under `sat.model`. The same model by another route is another row, as it is for the two hosts of
  gpt-oss-120b.
- `sat.nanodollars` is what the proxy counted against the free allowance. Nobody paid it.

**A task for Kaggle's own board.** `kaggle/exam_task.py` also defines the exam as a task in Kaggle's
sense, `streamline_the_cargo`: the practice half of one attempt, with the share of the bare cargo's
practice drag that the best outline removes as its score. Kaggle can run that for any of its models and
keep a board of its own. It is a practice score on one grid position, so it is not this board's number.
A run of the notebook writes the task's file next to the attempts. The notebook is private, and the
task has not been made public.
