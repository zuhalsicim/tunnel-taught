# Contributing

## Set up

Python side (the referee), with [uv](https://docs.astral.sh/uv/):

    uv sync
    uv run pytest
    uv run ruff check

Web side (the tunnel in the browser), with Node 24:

    cd web
    npm ci
    npm test
    npm run dev

## Rules of the house

- A number in the README or in `DECISIONS.md` comes from a script in `scripts/` and a file in `results/`.
  If you change the solver, run `python scripts/validate_referee.py` and update the numbers it moves.
- The referee has to give the same score for the same shape, on any batch size. There is a test for it.
  No random numbers in the solver.
- A choice that someone could reasonably have made differently gets an entry in `DECISIONS.md`:
  what we chose, what we measured, what we gave up.
- Code that reads what a designer sends gets a test in `tests/test_fuzz.py` or
  `web/tests/lattice.test.ts` that states its rule in words and lets Hypothesis or fast-check look for an
  answer that breaks it. A crash on any input is a bug, however unlikely the input.
- Comments say why, not what. If a line needs a comment to say what it does, rename things first.
- The Python solver and the browser solver are two implementations of one method. A change to the
  physics goes into both, and `web/tests/slow` checks the browser side against the reference numbers.
