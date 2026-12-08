# Tunnel-Taught: a wind tunnel as the judge of AI designers, and what the designers found in the judge

Zuhal Karadavut, ORCID 0009-0008-0228-3282
Report, version 0.1, December 2026. Code, data and every number: github.com/zuhalsicim/tunnel-taught

## Summary

A round cargo sits in a steady wind, and a designer draws a body around it. A lattice Boltzmann solver
simulates the air and returns one number, the drag coefficient. Twenty-six designers sat this task with
the same eight practice runs and the same official judge: sixteen hosted language models in twenty rows,
four Claude models working as agents through files, one provider's chat app and a blind random search.
The solver reproduces the Schäfer-Turek cylinder benchmark and runs on a laptop card, three cloud cards
and in a browser tab on WebGPU.

Three results. First, a coarse judge can be beaten by the grid: at 12 cells per cargo diameter the same
body reads up to 10 % apart depending only on where it sits, so the official judge averages four grid
positions on a grid twice as fine. Second, an optimiser that searched the practice judge for 2,048 runs
showed no clear sign of exploiting it: under the second judge its winners score 1.1 to 1.2 % lower officially than in
practice, and 48 shapes drawn blind score 1.5 % lower; the first judge gave the same picture. Third, the
655 answers of the sitting found four weak spots in the judge itself, and the review of their fix a fifth. Each was opened as a public issue with its evidence and closed by a
second judge, and every scored outline was measured again.

## 1. The task and the tunnel

The tunnel is a D2Q9 lattice Boltzmann solver with two relaxation times (TRT), a fixed-velocity inlet and a
fixed-pressure outlet (Zou and He), written in Python on NVIDIA Warp 1.20.
Walls are curved (Bouzidi interpolation) in the official judge and staircase in the practice judge. A
designer answers with an outline: a closed polygon around the cargo, inside a build box, at most a given
length and area. The score is the drag coefficient of body and cargo together, averaged over a window
at the end of the run. The bare cargo scores 1.509 in the official judge.

The same solver runs in TypeScript and WGSL on WebGPU in the browser and gives 1.5514 for the bare cargo
in the practice judge, where Python gives 1.5513 (single against double precision).

**Validation.** On the cylinder in a channel of Schäfer and Turek (1996) the solver gives, at Re 20,
drag 5.594 (reference band 5.57 to 5.59) and lift 0.0104 (0.0104 to 0.0110); at Re 100 peak drag 3.250
(3.22 to 3.24), peak lift 0.992 (0.99 to 1.01) and Strouhal number 0.302 (0.295 to 0.305). The small
excess in drag is the compressibility of the method and shrinks with the square of the wind speed.

**Reproducibility.** The same shape gives the same score for any batch size. The second judge's six trial
scores (36 numbers at four decimals) are identical on an RTX 3050, a Tesla T4 and an NVIDIA L4, and its
156 grid-study drags agree in every digit between the laptop card and the L4. Speed: 746 million cell
updates per second on the RTX 3050 (first judge), 2,269 million on the T4 and 4,947 million on the L4 in
batches of 16. The official judge also runs as a public web service on a free card
(huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk), which returns the recorded scores to the last digit.

## 2. Two judges: practice and official

Moving a shape by a fraction of a cell changes its drag. At 12 cells per cargo diameter, one position,
the bare cargo reads between 1.423 and 1.573; the five designs of the first trial lay within 5 % of each
other. Under the first judge, with curved walls at 12 cells, a jagged shape from the random search read 3.8 %
too low and would have won that trial. On a grid four times as fine it is third.

So there are two judges. The practice judge is one run at 12 cells with staircase walls, the same as the
browser tunnel. The official judge is the mean over four grid positions at 24 cells with curved walls,
reported with its spread; where the four positions differ by more than 5 % of their mean it gives no
score. Against a grid twice as fine the official judge reads six shapes 0.3 to 0.9 % high, and it puts
the trial's six shapes in the order of the 48-cell reference.

## 3. Can a search cheat the practice judge?

If the practice judge can be fooled, a designer who tries often enough should find shapes that fool it.
CMA-ES searched a twelve-parameter shape family for the lowest practice drag: 64 shapes per generation,
32 generations, 2,048 runs. Its best shape after 64 to 2,048 tries was scored officially, next to 48
tries drawn blind.

| Tries | Best practice drag | Its official drag | Official against practice |
|---|---|---|---|
| 64 | 1.136 | 1.124 | -1.1 % |
| 256 | 1.125 | 1.112 | -1.2 % |
| 512 | 1.124 | 1.112 | -1.1 % |
| 1,024 | 1.112 | 1.099 | -1.2 % |
| 2,048 | 1.110 | 1.098 | -1.1 % |
| 48 drawn blind | | 1.097 to 1.582 | -1.5 % on average, standard deviation 0.6 |

A search that fits the grid would produce winners that look better in practice than they are, compared
with shapes nobody selected. The gap between winners and blind shapes is 0.3 to 0.4 points and lies
that way, but it is inside the scatter of single shapes: the practice judge reads every shape a little
high, selected or not, and both judges put the blind shapes in nearly the same order (rank correlation 0.987).
The first version of the judge gave the same picture (winners 1.3 to 1.6 % lower, blind 1.8 %, rank
correlation 0.988). The search passed the two best designs of the first trial, made with eight practice
runs each, somewhere between 512 and 1,024 runs.

The shape family is smooth by construction. A designer that places single vertices can build steps the
size of a grid cell, which this family cannot; that question stays open as a public challenge.

## 4. The exam

One attempt is the task on paper, eight practice runs with their drag as feedback, and an official score
for the best outline. Designers came by five routes that are not equal: hosted models over chat
endpoints (the paper as the only message, no tools), Claude models as agents answering through files,
one provider's app through its chat window (with tools of its own), models on a Kaggle notebook scored at
home only if the home run would have told the model the same, word for word, and a blind random search.
Every answer is kept as it was written, and lost attempts stay on file. One exception: five answers
of two Gemini 4 Hydrogen attempts that broke off early in the sitting were not written down, because the
exam then wrote an attempt only at its end; since then an attempt that breaks off because its
endpoint fails keeps its answers. One stopped by hand still does not. The one such attempt
in the sitting went through the desk, and its line was written afterwards from its desk files.

The sitting: 26 designers with a score, 66 scored attempts, 655 answers. Selected rows (official drag,
second judge):

| Designer | Attempts | Best | Median | Worst |
|---|---|---|---|---|
| Claude Fable (agent) | 3 | 1.104 | 1.105 | 1.105 |
| Gemini 4 Neon (Kaggle) | 1 | 1.105 | 1.105 | 1.105 |
| Command A+ | 5 | 1.120 | 1.143 | 1.210 |
| Grok 4.7 (Kaggle) | 3 | 1.114 | 1.168 | 1.360 |
| Grok 4.7 Heavy (chat app, with tools) | 3 | 1.151 | 1.176 | 1.287 |
| Blind random search | 10 | 1.154 | 1.237 | 1.399 |
| Llama 3.3 70B | 1 of 3 | 1.476 | 1.476 | 1.476 |

What three attempts can say:

- One attempt ranks a shape, not a designer. Claude Sonnet tied for first in the trial with one attempt
  and stands at 1.183 after three. Grok 4.7 was second after one attempt and eleventh after three.
- Claude Fable's three attempts are each below every attempt of everybody else, within 0.002 of each
  other. First place is still a tie with Gemini 4 Neon's single attempt.
- Tools did not put a model in front: Grok 4.7 with web search and code in its app has a median of 1.176,
  without them 1.168.
- The same model scores differently by route: gpt-oss-120b has medians of 1.365 and 1.220 from two hosts.
- The blind search is nineteenth of twenty-six. Fifteen designers beat its median with every attempt.

## 5. What the designers found in the judge

The 655 answers were not written to test the judge, and they found four weak spots in it. A fifth turned
up while the fix for those four was reviewed:

| Weak spot | Evidence | What the second judge does |
|---|---|---|
| Runs blew up for tall bodies | 94 answers got no number, all bodies two cargo diameters tall or more | thicker air before the outlet; 58 of 86 such outlines now run |
| A score where grid positions disagreed | one outline scored 8.86 with 3.6 between positions | no score above 5 % disagreement |
| A tail thinner than a cell | six outlines were a different body at each position | a wall on every link the outline crosses; spreads from 0.04-0.13 down to 0.003-0.015 |
| The averaging window ended on a whole step | processor and card differed in the fifth decimal | window ends between steps; devices agree to under a millionth |
| A plate without thickness | a wall at three grid positions and nothing at the fourth | refused before the tunnel |

Every scored outline was measured again: 54 of 66 scores moved by less than 0.5 %, ten rose by more than
1 %, the first two places changed sides inside a tie and four attempts lost their score to the new rule.

## 6. Limits

One task, one to ten attempts per designer, so the board is not a ranking of models. The routes differ
in instructions, tools and thinking time. The flow is two-dimensional and laminar. The laptop's speed
figure is still the first judge's, because its card has been shared with other work since. Tall bodies
get a rough number: for the 58 that now run, the task's tunnel is a median of 4.9 % away from a tunnel
twice as long. The designers practised against the first judge.

## 7. What comes next

A small open model trained with the tunnel's drag as its only reward ("Teach it"), and open challenges to
get a shape past the judge by the grid, to mislead a design agent with planted text, and to get past an
API's access rules ("Break it").

## Data and code

Apache-2.0 licence. Every number in this report comes from a script in `scripts/` and a file in `results/` of the
repository; `DECISIONS.md` gives each choice with its measurement. Raw results are also on Hugging Face
(ZuhalSicim/tunnel-taught-results).
