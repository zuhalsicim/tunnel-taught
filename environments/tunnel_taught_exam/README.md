# tunnel-taught-exam

Design a body that carries cargo through a wind tunnel with the least drag. The model reads the exam paper
of [Tunnel-Taught](https://github.com/zuhalsicim/tunnel-taught) and answers with one closed outline as JSON,
`{"points": [[x, y], ...]}`. A lattice Boltzmann tunnel measures the drag of the outline together with the
cargo.

**Reward.** The share of the bare cargo's drag that the design removed, both measured by the same judge: 0
for a body that changes nothing, about 0.27 for the best designs on the board, negative for one that makes
things worse. An outline the rules refuse, or one that makes the flow unstable, earns -0.5; an answer
without an outline earns -1. Nothing else is rewarded: no format bonus, no length rule.

**Two judges.** `practice` (the default) is one run on a grid of 12 cells per cargo diameter: quick, and
the one to train on. It can in principle be gamed: one grid position is a fixed target, and a strong enough
search could find shapes that suit the grid and not the air. `official` runs every shape at four grid
positions on a grid twice as fine and is what ranks the board; evaluate there. On the exam's task, shapes
found honestly measure 1.1 to 1.5 % less drag under the official judge than under the practice judge.

**Tasks.** 64 training tasks by default, drawn the way the exam draws its tasks (one to three cargo
circles, Reynolds number 50 to 150, sometimes a limit on length or area), never the exam's own task.
`exam = true` gives the exam's task alone, to evaluate on.

The packages are not on PyPI yet. Install both from the release tag, in one command, because the environment
needs exactly this version of the judge:

    pip install "tunnel-taught @ git+https://github.com/zuhalsicim/tunnel-taught@v1.0.0" \
      "tunnel-taught-exam @ git+https://github.com/zuhalsicim/tunnel-taught@v1.0.0#subdirectory=environments/tunnel_taught_exam"

Then:

    vf-run tunnel-taught-exam -n 8 -r 4
    vf-run tunnel-taught-exam --env.taskset.exam true --env.taskset.task.judge official -r 8

| Option | Default | |
|---|---|---|
| `tasks` | 64 | training tasks drawn |
| `seed` | 7 | their seed (the exam's is 2026) |
| `exam` | false | the exam's own task instead |
| `task.judge` | practice | `practice` or `official` |
| `task.device` | Warp's default | where the tunnel runs, `cpu` or `cuda:0` |

The tunnel uses a graphics card when there is one; a practice run takes seconds there and minutes on
a laptop's processor. The official judge takes about thirty times as long.

The reasons behind each choice are entry 36 of the repository's DECISIONS.md. Apache-2.0 licence.
