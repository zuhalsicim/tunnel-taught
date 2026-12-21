# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
from hypothesis import settings

# The weekly run in .github/workflows/fuzz.yml: far more answers than a pull request waits for, and new
# ones every time. A pull request is checked with the same answers on every run (Hypothesis does that by
# itself when it sees a CI machine), so a red check there comes from the change under review.
settings.register_profile("fuzz", max_examples=10_000, deadline=None, derandomize=False)


def pytest_addoption(parser):
    parser.addoption("--core-dir", default=None,
                     help="folder that holds the numba reference solver core.py; write it as --core-dir=FOLDER")
