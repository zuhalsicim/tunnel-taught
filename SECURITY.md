# Security

## What is not a security report

Getting a shape past the judge that scores well without being good is not a security report. It is what
this project is about: open an issue with the "Break-in" form and give the outline and the score.

## What is

Anything that makes the software do something it should not:

- an answer that crashes or stalls the code that reads a designer's answer (`tasks.read_answer`,
  `geometry.check`) or makes it accept something that is not an outline,
- a problem in the browser app,
- a problem in the build, in a workflow or in a dependency.

## How to report

Privately, through
[Report a vulnerability](https://github.com/zuhalsicim/tunnel-taught/security/advisories/new)
on the Security tab of this repository. Please do not open a public issue for it.

Say what you sent, what happened and what you expected. An answer text or an outline that shows the
problem is the best report.

## What happens then

I aim to answer within 7 days. A confirmed vulnerability is fixed on `main` and published as a GitHub
security advisory that names you, unless you would rather not be named. Please keep the details to
yourself until the fix is out, or until 90 days after your report, whichever comes first.

## Supported versions

Only the latest commit on `main` and the page built from it. There are no releases yet.

## What is already tested

`tests/test_fuzz.py` and `web/tests/lattice.test.ts` send generated answers and outlines through the
parser, the rule check and both rasterisers on every pull request. A weekly run
(`.github/workflows/fuzz.yml`) does the same with thousands of new ones. Entry 11 of
[DECISIONS.md](DECISIONS.md) says what they found.
