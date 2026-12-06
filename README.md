# Tunnel-Taught

A wind tunnel that scores designs, and the experiments built around it.

A round cargo sits in a steady wind. A designer draws a body around it. The tunnel simulates the air
around the body and returns one number, the drag coefficient. Lower is better. Language models,
optimisers and people get the same task, the same number of tunnel runs and the same judge.

The judge is a flow solver and not a model, so nobody can talk it round. Whether it can be cheated
is a different question, and one this repository is built to answer with numbers.

The tunnel runs in a browser at [zuhalsicimkaradavut.com/tunnel-taught](https://zuhalsicimkaradavut.com/tunnel-taught/):
draw a body and read its drag a few seconds later.

## What works today

- **The judge** (`src/tunnel_taught`). A lattice Boltzmann solver in Python on NVIDIA Warp. It scores a
  batch of shapes at once on a graphics card and falls back to the processor. It reproduces the
  published cylinder benchmark and gives the same score for the same shape on any batch size.
- **The tunnel in the browser** (`web`). The same method in TypeScript and WGSL on WebGPU, with a
  fallback that needs no graphics card. Draw a shape and get its drag in a few seconds.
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
- **A first sitting** (`results/exam`, `scripts/exam_board.py`). Twenty-three designers with a score,
  66 scored attempts, 623 answers, each kept as it was written. One designer repeated its score three
  times within 0.002, and the blind search ended sixteenth of twenty-three
  ([entry 12](DECISIONS.md#12-the-first-sitting-and-what-three-attempts-can-say),
  [entry 13](DECISIONS.md#13-the-rows-that-came-after-the-first-board),
  [entry 14](DECISIONS.md#14-a-fourth-route-the-chat-window-of-a-provider),
  [entry 15](DECISIONS.md#15-a-fifth-route-sat-on-kaggle-scored-at-home)). The trial before it, with
  one attempt each, had ranked shapes and not designers.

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
| Speed on a Kaggle graphics card (Tesla T4) | 2,455 million cell updates per second | in batches of 16; 3.3 times the laptop's card |
| The trial's six official scores, run again on that card | 36 numbers, none differs | drag, spread and four grid positions a shape, at the four decimals on record |

The two drag values sit just above their bands. The remainder is the compressibility of the method and
shrinks with the square of the wind speed; `DECISIONS.md`, entry 3, has the whole series.

    uv run python scripts/validate_referee.py a b c d e   # reference, grid, smoothness, speed, benchmark
    uv run python scripts/validate_referee.py d f         # speed and the recorded scores, on whichever card runs it
    uv run python scripts/judge_study.py                  # grid positions, grids and wall rules
    uv run python scripts/device_study.py                 # a processor and a card on the same three outlines
    uv run python scripts/damping_study.py                # tall bodies in six tunnels, with and without the damping stretch
    uv run python scripts/rescore_exam.py                 # every scored outline of the sitting under the judge of today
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

## The third finding: one attempt ranks a shape, not a designer

Twenty-three designers have a score on the exam's first task: fourteen hosted language models in
seventeen rows, four Claude models as agents at a desk of files, one provider's app that answered through
its chat window, and a blind random search. A row is a model as one route served it, so gpt-oss-120b has
three rows and Gemini 3.8 Flash two, and Grok 4.7 and Claude Opus stand once over an endpoint and once in
the app or at the desk. Most had one to three attempts, Command A+ five, the blind search ten.
Three more have no score: Qwen 3.8 27B never answered, the Gemini app left its one attempt after the
first run, and none of the sixteen outlines of GPT-5.4 nano gave a number.

| Designer | Attempts scored | Best | Median | Worst | Drag removed | First run to best run | Refused answers | Minutes |
|---|---|---|---|---|---|---|---|---|
| claude-fable | 3 of 3 | 1.103 | 1.104 | 1.106 | 27 % | 1.16 to 1.13 | 0.0 | 26 |
| command-a-plus | 5 of 5 | 1.116 | 1.139 | 1.199 | 25 % | 1.37 to 1.16 | 0.4 | 30 |
| gemini-3.8-flash-kaggle | 1 of 1 | 1.141 | 1.141 | 1.141 | 25 % | 1.24 to 1.17 | 0.0 | 4 |
| claude-opus | 3 of 3 | 1.134 | 1.146 | 1.182 | 25 % | 1.26 to 1.17 | 0.0 | 4 |
| gemini-4-argon-kaggle | 3 of 3 | 1.111 | 1.155 | 1.159 | 24 % | 1.22 to 1.18 | 0.0 | 2 |
| gemini-3.8-flash | 2 of 2, 7 lost | 1.150 | 1.158 | 1.165 | 24 % | 1.28 to 1.19 | 0.0 | 6 |
| gemini-4-hydrogen | 1 of 1, 2 lost | 1.159 | 1.159 | 1.159 | 24 % | 1.24 to 1.20 | 0.0 | 28 |
| gpt-6.2-sol-kaggle | 3 of 3 | 1.136 | 1.161 | 1.167 | 24 % | 1.21 to 1.19 | 0.0 | 2 |
| grok-4.7-kaggle | 3 of 3 | 1.115 | 1.169 | 1.320 | 23 % | 1.23 to 1.21 | 0.0 | 18 |
| grok-4.7-heavy-chat | 3 of 3 | 1.152 | 1.173 | 1.282 | 23 % | 1.39 to 1.19 | 0.0 | 11 |
| claude-sonnet | 3 of 3 | 1.178 | 1.184 | 1.195 | 22 % | 1.31 to 1.20 | 0.0 | 4 |
| claude-haiku | 3 of 3 | 1.156 | 1.186 | 1.212 | 22 % | 1.61 to 1.23 | 0.0 | 4 |
| deepseek-v4-pro | 2 of 2 | 1.185 | 1.188 | 1.192 | 22 % | 1.82 to 1.22 | 0.0 | 77 |
| claude-opus-5-5-kaggle | 3 of 3 | 1.196 | 1.199 | 1.205 | 21 % | 1.25 to 1.23 | 0.0 | 2 |
| gpt-oss-120b-cerebras | 3 of 3 | 1.204 | 1.207 | 1.288 | 21 % | 1.56 to 1.23 | 0.3 | 4 |
| random-search | 10 of 10 | 1.154 | 1.236 | 1.403 | 19 % | 1.76 to 1.26 | 5.5 | 1 |
| nemotron-3-ultra | 3 of 3 | 1.199 | 1.278 | 1.397 | 16 % | 1.44 to 1.30 | 0.3 | 33 |
| gemma-4-31b-kaggle | 1 of 1 | 1.296 | 1.296 | 1.296 | 15 % | 1.45 to 1.33 | 0.0 | 18 |
| gpt-oss-120b-kaggle | 1 of 1 | 1.316 | 1.316 | 1.316 | 13 % | 1.50 to 1.33 | 0.0 | 2 |
| gpt-oss-120b | 3 of 3 | 1.216 | 1.342 | 1.359 | 12 % | 1.79 to 1.31 | 2.0 | 4 |
| mistral-small-3.1 | 3 of 3 | 1.247 | 1.394 | 1.422 | 8 % | 2.49 to 1.40 | 0.0 | 1 |
| llama-4-scout | 1 of 1, 2 lost | 1.519 | 1.519 | 1.519 | 0 % | 2.06 to 1.56 | 2.0 | 4 |
| llama-3.3-70b | 3 of 3 | 1.454 | 3.138 | 8.862 | -107 % | 3.09 to 3.07 | 4.7 | 2 |
| gpt-5.4-nano-2026-03-17-kaggle | 0 of 1 | | | | | | | |
| gemini-4-carbon-chat | 0 of 0, 1 lost | | | | | | | |
| qwen-3.8-27b | 0 of 0, 3 lost | | | | | | | |

The drags are official scores, and the bare cargo has 1.519. `DECISIONS.md`, entry 12, explains every
column and three routes into the exam, entry 14 a fourth and entry 15 a fifth. The routes are not equal.

- Claude Fable scored 1.1035, 1.1038 and 1.1057. Each of its attempts is below every attempt of everybody
  else. It had eight practice runs per attempt; the optimiser of the second finding passed that level
  between 512 and 1,024.
- Claude Sonnet looked tied for first in the trial with 1.104. After three attempts it stands at 1.184.
  The one attempt had ranked a shape.
- One attempt put Grok 4.7 second, and three put it ninth. Over Kaggle's chat endpoint it scored 1.115
  in its first attempt and stood second on the board. Its next two gave 1.320 and 1.169. GPT-6.2 Sol
  went from third to eighth the same way (1.136, then 1.167 and 1.161). Gemini 4 Argon went the other
  way: its third attempt, 1.111, is the best single attempt of anybody but Claude Fable, and its median
  stayed at 1.155 ([entry 15](DECISIONS.md#15-a-fifth-route-sat-on-kaggle-scored-at-home)).
- The blind search is sixteenth of twenty-three. Twelve designers beat its median with every attempt,
  two of them with a single attempt, and still its better attempts beat the worst attempt of six of them
  in 3 or 4 cases of 10.
- Second place is not settled. Command A+ stood fourth after two attempts and is second after five. Those
  five run from 1.116 to 1.199, and seven other rows lie inside that range from end to end.
- Tools did not put a model in front. Grok 4.7 sat in its maker's app, in the setting "Heavy", which
  searched the web and ran commands while it answered, and over Kaggle's chat endpoint, in a request
  that names no tools. The two rows stand next to each other, ninth and tenth: a median of 1.169 without
  the app and 1.173 with it, and each has one attempt worse than the median of the blind search (1.320
  and 1.282). The eight designers above both were given nothing to search or calculate with
  ([entry 14](DECISIONS.md#14-a-fourth-route-the-chat-window-of-a-provider)).
- One app left the exam. The Gemini app gave one outline. The exam's next message was that outline's
  drag, area and length and the number of runs left, and the app replied that the request would go
  against its guidelines. Its one attempt is on file as lost (entry 14).
- The same model scored differently by route. gpt-oss-120b has a median of 1.342 from one host and 1.207
  from another, with blind search in between, and 1.316 in its one attempt on Kaggle. Gemini 3.8 Flash
  scored 1.150 and 1.165 at its maker's endpoint and 1.141 on Kaggle. Claude Opus has a median of 1.146
  as an agent at the desk, where it may think between answers for as long as it likes, and Claude Opus
  5.5 has 1.199 over Kaggle's chat endpoint, with about seventy seconds of thinking an attempt: the best
  of its three attempts there, 1.196, is behind the worst of the three at the desk, 1.182. Three
  attempts a side or fewer prove nothing yet, but a row is a model as one route served it
  ([entry 13](DECISIONS.md#13-the-rows-that-came-after-the-first-board),
  [entry 15](DECISIONS.md#15-a-fifth-route-sat-on-kaggle-scored-at-home)).
- Two models did not improve on the bare cargo. Llama 4 Scout ended on the cargo itself, and Llama 3.3 70B
  twice built a body with two and almost six times its drag.
- One model got no number at all. GPT-5.4 nano gave sixteen outlines on Kaggle. Fifteen were as long and
  as high as the whole build box, which makes the practice run unstable, and one was larger than the box
  (entry 15).

The sitting also showed where the judge is weak. The practice run blows up for tall bodies: 94 of the 623
answers got no number for that reason. For a body that fills the whole build box the official score
differs by 3.6 between grid positions. And a processor and a graphics card do not measure every outline
alike: in one of 24 practice runs they differed in the fifth decimal. The two flows had the same mean
drag to within a ten-millionth; the stretch of the run that the mean is taken over ended one step later
on the processor (`results/device_study.jsonl`). That is why an attempt sat on a processor is confirmed
on a processor (entry 15). None of the three decides a place on this board. The first two are on the
list for the open challenge.

This is not a ranking of models. It is one task, five attempts or fewer per model, and five routes into
the exam that give a designer different amounts of time to think and, in one of them, tools.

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
    uv run python scripts/exam_board.py --table

An attempt is printed as one line, and the board reads the files in `results/exam`, so each line is added
to its designer's file. The first command adds attempts 10 to 12 of the blind baseline to the ten of the
first sitting. The second lets you sit the exam yourself, through files. The third scores attempts whose
practice half was sat on another machine; `kaggle/` holds what a Kaggle notebook needs for that half.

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
- [The brief for an agent at the desk](docs/desk-brief.md): what the four Claude models were told.
- [Contributing](CONTRIBUTING.md): set-up and the rules of the house.

## What comes next

The exam over a fixed set of tasks with enough repeats for confidence intervals, a small language model
that is trained with the tunnel's drag as its only reward, and an open challenge to get a shape past
the judge that only wins because of the grid. The first sitting is one task. The other two have not
started.

## Licence

MIT. See [LICENSE](LICENSE).
