# Bodies from other people's work, in this tunnel

The exam asks for a body around a round cargo. The tunnel itself takes any outline. This page puts five
public bodies through it, each from published work, at the exam's settings: Reynolds number 100 on the
tunnel's unit length, wind 0.06 in lattice units, 8 flow-throughs, and the official judge (24 cells per
unit, curved walls, the mean over four positions of the body against the grid). The official judge also
refuses a score when the four positions disagree by more than 5 %. Here it refused the three square
plans, which were then measured on a grid twice as fine.
The lift is the mean over the same four runs.

Every number below is copied from `results/their_shapes/`, written by `scripts/their_shapes.py`. The runs
used a laptop RTX 3050. Why the page exists and how the searches were set up is entry 49 of
[DECISIONS.md](../DECISIONS.md).

What these numbers are not: 2D sections at Reynolds numbers of a few hundred, in a slightly compressible
lattice Boltzmann fluid with no turbulence model, in an open tunnel with no ground. They are not the
numbers of the solvers and experiments these bodies come from, and they are not meant to be.

Drag and lift are per tunnel unit (the exam's cargo diameter), as everywhere in this repository.

## The cylinder

The body of the benchmark the referee is checked against (Schaefer and Turek 1996; entry 3). In the exam
it is the cargo. Officially 1.5089, spread 0.0315. The taught designer's bodies around it are on the
board; the picture shows the fifth best of its ten, official drag 1.1026.

![The cylinder](../results/their_shapes/cylinder.png)

The speed of the tunnel, in the million lattice updates per second that lattice Boltzmann codes are
usually measured in, comes from the free cards that timed the current judge (entry 16): Kaggle's T4,
1,742 for one body and 2,269 in batches of 16 (`results/referee_t4.jsonl`); a Colab L4, 3,379 and 4,947
(`results/referee_l4.jsonl`). The laptop was shared with other jobs during these runs and was not timed.

## The Ahmed body

Centre-line section of the Ahmed body (Ahmed, Ramm and Faltin 1984, SAE 840300): 1044 mm long, 288 mm
high, front edges rounded with 100 mm, a 222 mm slanted rear face at 25 degrees (read as the length of
the face), scaled to 3 units long. No ground and no stilts.

| | Drag | Lift | Spread |
|---|---|---|---|
| Ahmed body, 25 degrees | 1.1900 | 0.1914 | 0.0070 |
| best fairing that holds the whole body, CMA-ES, 480 tries | 1.3418 | 0.1786 | 0.0053 |

CMA-ES searched a smooth body that has to hold the whole Ahmed body (12 numbers: nose, tail, the two
exponents of the class function, four Bernstein terms per side), on the practice judge. Its best try has
12.8 % more drag than the bare body when both are measured officially. It is 4.73 long against 3.0. At
300 on the length, the search found no fairing that pays for its extra skin.

![The Ahmed body and the best fairing](../results/their_shapes/ahmed-25.png)

## A NACA 2412 on three grids

NACA 2412 from the four-digit equations, closed trailing edge, chord 3, 4 degrees nose up. AirfRANS
(Bonnet et al. 2022) draws its aerofoils from the NACA four- and five-digit series. The same body on
three grids, each at four positions:

| Cells per unit | Drag | Lift | Lift over drag | Spread |
|---|---|---|---|---|
| 12 | 0.7738 | 0.6295 | 0.814 | 0.0275 |
| 24, official | 0.7642 | 0.6538 | 0.856 | 0.0140 |
| 48 | 0.7607 | 0.6573 | 0.864 | 0.0046 |

From 12 to 24 cells the drag moves by 1.3 % and from 24 to 48 by 0.5 %; the lift by 3.9 % and then 0.5 %.
On 12 cells the four positions differ by more than the step to 24 cells moves the mean.

![NACA 2412](../results/their_shapes/naca-2412-4deg.png)

## Lift over drag from a NACA 0012

The 2D task of Baque, Remelli, Fleuret and Fua (Geodesic Convolutional Shape Optimization, ICML 2018):
start from a NACA aerofoil and maximise lift over drag. Here the start is the NACA 0012, chord 3, 4 degrees
nose up. CMA-ES searched aerofoils of the same chord and angle (round nose, sharp tail, four Bernstein
terms per side, 8 numbers) that keep at least the NACA 0012's area: 30 generations of 16 on the practice
judge, then the start and the best try measured officially.

| | Drag | Lift | Lift over drag | Area | Spread |
|---|---|---|---|---|---|
| NACA 0012 at 4 degrees | 0.7563 | 0.5693 | 0.753 | 0.735 | 0.0108 |
| best of 480 tries | 0.8781 | 1.0933 | 1.245 | 0.865 | 0.0079 |

Lift over drag rose by 65 %. The practice judge had read 1.268 for the winner, under 2 % more than the
official judge. Five of the eight numbers ended at the edge of the search box (four at zero, one at 0.58 of
0.6). At 300 on the chord, lift over drag stays near 1; at the Reynolds numbers of real wings it is far
higher.

![NACA 0012 and the best try](../results/their_shapes/naca-0012-4deg.png)

## A tower's floor plan in three wind directions

The AIJ cases are the reference for pedestrian wind around buildings; Case D is a 100 m tower among
blocks, measured for wind from 0, 22.5 and 45 degrees. The pages on Case D give no footprint, so the plan
here is a square of side 1, alone, in the same three directions, and once more with its edges rounded with
0.15 of the side.

| Wind | 24 cells: mean drag, spread | 48 cells: drag, spread |
|---|---|---|
| 0 degrees, on a face | 1.6627, 5.6 %: no score | 1.6640, 2.2 % |
| 22.5 degrees | 2.4684, 7.0 %: no score | 2.5504, 2.2 % |
| 45 degrees, on a corner | 3.0265, 11.6 %: no score | 3.1279, 4.7 % |
| 0 degrees, edges rounded | 1.5553, 0.7 % | not run |

On the official grid the four grid positions disagree about every sharp plan by more than the judge's 5 %,
so it gives none of them a score. On a grid twice as fine they agree, and the face-on score, 1.6640, is
within 0.1 % of the refused 24-cell mean. Rounded edges lower the face-on drag by 6.5 % (against the
48-cell score of the sharp plan) and bring the positions within 0.7 % of each other.

![Square plan, wind on a face and on a corner](../results/their_shapes/tower.png)
