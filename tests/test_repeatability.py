# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The study of the force sum changes the solver's source, so it has to notice when that source moves on."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import repeatability  # noqa: E402


@pytest.mark.parametrize("kind", ["float32", "float64"])
def test_only_the_type_of_the_sum_changes(kind):
    published = Path(repeatability.tunnel.__file__).read_text(encoding="utf-8").splitlines()
    changed = repeatability.source_with(kind).splitlines()
    assert len(changed) == len(published)
    assert sum(a != b for a, b in zip(changed, published, strict=True)) == 5


def test_two_cards_gave_the_same_drag_for_the_same_outline():
    recorded = {row["check"]: row for row in repeatability.lines(ROOT / "results/repeatability.jsonl")}
    counted = json.loads(json.dumps(repeatability.cards()))
    assert counted == {key: recorded["cards"][key] for key in counted}
    assert counted["same_in_every_digit"] == counted["simulations"] == 54
