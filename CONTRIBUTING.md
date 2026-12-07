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

## How a change gets in

- `main` takes pull requests only, squashed into one commit each. The checks `referee` (Python tests and
  lint) and `web` (types, tests and build of the page) have to be green, and every review thread has to
  be resolved.
- Every pull request is also read by CodeQL, by a dependency review that stops a known-vulnerable
  package, and by two review bots, CodeRabbit and Macroscope. A finding is fixed or answered in its
  thread, not waved through.
- A pull request that enters a designer on the open board also has to pass the check `board`, which runs
  every attempt of the entry again with the code of `main` (README, "Enter the open board").
- A pull request that changes the page gets a built copy of it from Vercel, so a change can be tried
  before it is merged. The link in the pull request opens for whoever is signed in to the project's
  Vercel account, and the copies ask search engines not to list them (`web/vercel.json`). The page itself
  is the one that the `site` workflow publishes from `main`.
- Dependabot looks once a week for newer versions of the Python packages, the npm packages of the page and
  the actions in the workflows. It waits a week after a release before it proposes it
  (`.github/dependabot.yml`). The wait holds for the package an update names, not for the packages the
  lock file draws in along with it.
- An update of Python packages from Dependabot is merged by Mergify when none of its versions is a major
  one and its rule is green: `referee`, `web`, the dependency review and CodeQL have passed, no job of
  the code scanning and no check of a review bot has failed or is still running, no thread is open and
  no review asks for changes (`.mergify.yml`). The review bots are no condition of their own: a failed
  check or an open thread of theirs holds the merge; a finding that stands only in the text of a review
  does not, and neither does a bot that has not started. The rule shows on such a pull request as the
  check `Mergify Merge Protections`. It applies to no other pull request, and Mergify merges nothing
  that no rule applies to.
- Everything else waits for a person: a major version; an update of an action, because an updated action
  would take part in judging itself; and an update of the page's npm packages, because a merge into
  `main` publishes the page.
