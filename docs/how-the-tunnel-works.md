# How the tunnel works

This page explains the referee from the ground up: what it measures, how it computes the flow,
and how far its numbers can be trusted. The reasons for each choice are in `DECISIONS.md`.

## What is measured

A body sits in a steady wind of speed U. The air pushes it downstream with a force F per unit depth.
The score is the drag coefficient

    C_d = 2 F / (rho U^2 D)

where D is the diameter of the first cargo. D stays the reference length whatever the designer builds
around the cargo, so a longer or fatter body cannot make its coefficient look better by being bigger.
The force across the wind, made dimensionless the same way, is the lift coefficient.

The one number that sets the character of the flow is the Reynolds number Re = U D / nu, with nu the
viscosity. At Re 100 the wake behind a round body is unstable: vortices peel off alternately from the top
and the bottom and travel downstream as a vortex street. Drag and lift then oscillate, which is why the
score is a time average (entry 4 of the decisions).

Two things cause drag here. Pressure drag comes from the low pressure in the wake behind a blunt body.
Friction drag comes from the air rubbing along the surface. A long tail closes the wake and removes
pressure drag, but adds surface and so adds friction. The best shape is a trade between the two, which is
what makes the task a real design problem and not "make it as long as possible".

## Lattice Boltzmann in six sentences

The fluid is not described by velocity and pressure directly. Each cell of a square grid holds nine numbers,
the populations: how much fluid is at rest, and how much is moving to each of the eight neighbours.
One time step has two parts. In streaming, every population moves to the neighbour it points at.
In collision, the nine populations of a cell are pulled towards the equilibrium that has the same mass and
momentum. Density is the sum of the populations and momentum is their sum weighted by direction.
How fast collision pulls towards equilibrium sets the viscosity: nu = (tau - 1/2) / 3 in grid units.

It can be shown that the result follows the Navier-Stokes equations for slow flow, with an error that
grows with the square of the Mach number. The tunnel runs at U = 0.06 grid cells per step. The speed of
sound on this grid is 1/sqrt(3), so the Mach number is about 0.10. In the cylinder benchmark that error is 1.3 % of the drag (entry 3 of the
decisions).

## Two relaxation times

Each pair of opposite populations is split into its even part (their mean) and its odd part (half their
difference). The even parts relax at the rate that sets the viscosity. The odd parts relax at a second rate
chosen so that (tau_even - 1/2)(tau_odd - 1/2) = 3/16. With that value a straight bounce-back wall sits
exactly halfway between the last fluid cell and the first solid cell at every viscosity.

## Walls

The simplest wall rule is bounce-back: a population that would move into a solid cell is sent back where
it came from. The wall then lies halfway between the two cells. For a slanted or curved surface that
gives a staircase, and the staircase is slightly too rough and moves in jumps when the shape changes a
little. The curved-wall rule keeps, for every link that crosses the surface, the fraction of the link that
lies in the fluid, and interpolates the returning population accordingly (Bouzidi, Firdaouss and Lallemand,
2001). The drag then changes smoothly when the shape changes smoothly. The rule needs a grid that resolves
the shape: at 12 cells per diameter it is no more reliable than the staircase (entry 8 of the decisions).

A part of the body can be thinner than a cell: the end of a long tail, a fin. Then no cell centre lies
inside it, and a rule that only asks which cells are solid sees air where the body is. How much of a thin
tail it sees depends on where the body sits on the grid. So the tunnel also asks of every link between two
fluid cells whether the outline crosses it. Such a link ends at a wall from both sides, and the thin part
is a thin plate at every position (entry 16 of the decisions).

A part with no thickness at all is another matter: two edges of the outline that lie on each other, like a
line walked out and back. A grid whose cell centres lie exactly on that line cannot see such a plate,
because a crossing at the very end of a link cuts nothing, and a grid beside it can. No choice of wall rule
makes those two grids agree without moving every other body, so the rules of the exam refuse the outline:
no two edges may lie on each other, and every part of the body needs a thickness (entry 16).

## Wind in, wind out

At the inlet the velocity is fixed to the wind speed and at the outlet the density is fixed to one, both by
the rule of Zou and He (1997), which fills in the unknown populations from the known ones. Top and bottom
are periodic. The tunnel is therefore one of an endless stack of identical tunnels, 10 cargo diameters
apart. The neighbours squeeze the flow a little and raise the drag compared with open air. Every designer
faces the same tunnel, so the comparison is fair, but the numbers are tunnel numbers, not open-air ones.

A fixed density at the outlet lets nothing through that disagrees with it. A tunnel with a fixed velocity
at one end and a fixed pressure at the other is also a pipe closed at one end and open at the other, and a
sound wave in it comes back after four tunnel lengths. In the first sitting the runs that failed nearly
all failed at the outlet first, and the drag of one large body swung with exactly that period and grew.
So over the last 3 cargo diameters before the outlet the air thickens: the viscosity rises with the square
of the way into that stretch, until the Reynolds number is 4 at the outlet where it is 100 in the tunnel.
Of the 86 outlines whose runs had failed in the first sitting, 58 run to the end with the stretch and one
without it. For a slender body the stretch changes the drag by less than half a percent. A tall body gets
a number that is good enough to say it is bad and too rough to rank it against another tall one
(entry 16 of the decisions).

For the check against the published benchmark the tunnel has a second mode, a channel: solid walls at top
and bottom and a parabolic wind profile at the inlet (entry 3 of the decisions).

## Force on the body

Every population that bounces off the wall reverses its momentum, and the wall receives the difference.
Summing that over all links that touch the body gives the force in each step. Nothing is differentiated
and no pressure is integrated over the staircase, which keeps the force accurate on a coarse grid.

## A run

- Grid: n cells per cargo diameter. The tunnel is 20 diameters long and 10 high, the cargo sits 5 from the inlet.
- Start: uniform wind plus a fixed side wind of 1 % (entry 5 of the decisions).
- Length: 8 flow-throughs, that is 8 times the time the wind needs to cross the tunnel.
- A run can fail. For some tall bodies the flow becomes unstable on this grid, and the run gives no drag
  ("the flow became unstable for this shape"). In the exam that still costs a run.
- Score: mean drag coefficient over the second half, over whole shedding periods. A period begins where
  the lift crosses its mean upwards, which happens between two steps; the mean runs from the first such
  point to the last, and the part steps at both ends count by their share (entry 16 of the decisions).

## Two judges

One run depends a little on where the body sits on the grid, because a grid cannot tell a wall at 3.2 cells
from a wall at 3.4 cells exactly. So there are two judges.

The practice judge is one run at 12 cells per diameter with staircase walls. It is the tunnel of the web
page and takes about a second on a laptop graphics card. A designer may use it as often as the budget allows.

The official judge runs the shape at four positions, each shifted by a fraction of a cell, at 24 cells per
diameter with curved walls. The score is the mean of the four, and the spread between them is reported with
it. Two shapes whose scores are closer than their spreads are tied. The measurements behind these settings
are entry 8 of the decisions.

The four runs can also disagree outright. One body of the first sitting, as high as the whole build box,
was scored 8.86 by the first judge with 3.6 between its four positions. A mean of such numbers measures
nothing. So the official judge gives a score only where the spread is at most 5 % of the mean. Otherwise
it gives no drag, says that the grid positions disagree about the shape, and reports the four numbers
(entry 16).

## How far the numbers can be trusted

| Source of error | Size | How it is handled |
|---|---|---|
| Grid and grid position | official score 0.3 to 0.9 % above a grid twice as fine; 0.3 to 2.1 % between positions | mean over four positions, spread reported, close results tied, no score above 5 % |
| Parts thinner than a cell | under the first judge a different body at each position, up to 10 % between them | a wall on every link the outline crosses; a part without thickness is refused |
| Outlet | slender bodies within 0.4 % of a tunnel twice as long; tall ones a median of 4.9 % away | thicker air before the outlet; a tall body is told apart from a good one, not ranked against another tall one |
| Staircase wall | drag 2.2 to 2.7 % high and peak lift 9 % high in the cylinder benchmark | curved-wall rule in the official judge |
| Compressibility | 1.3 % of the drag in the cylinder benchmark | same for every designer |
| Processor against graphics card, same code | less than a millionth of the drag on three outlines | the mean ends between two steps; an attempt sat elsewhere is run again at home |
| Single precision on a graphics card | 0.02 % on two test shapes | the official score is final, the browser's is practice |
| Neighbouring tunnels (periodic top and bottom) | raises all drags | same for every designer |

## What it is not

It is a two-dimensional, slow, laminar tunnel. Real air around a real vehicle is three-dimensional and
turbulent, and a shape that wins here is not a design for a car or a wing. The tunnel is an exam with
exact, checkable rules: every designer gets the same physics, and nobody can talk the judge round.
