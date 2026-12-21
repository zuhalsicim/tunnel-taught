# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the modularised drag-floor adjoint parameterisation and reporting helpers."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import drag_floor  # noqa: E402
import drag_floor_adjoint as adj  # noqa: E402
import drag_floor_reporting as rep  # noqa: E402

from tunnel_taught import geometry  # noqa: E402


def test_bump_weights_are_symmetric_and_normalised() -> None:
    weights = adj.bump_weights(40)
    assert weights.shape == (40,)
    assert np.all(weights > 0.0)
    assert np.isclose(float(weights.sum()), 1.0, atol=1e-12)
    assert np.allclose(weights, weights[::-1], atol=1e-12)
    assert weights[20] > weights[0]


def test_outline_parameterisation_and_projection_preserve_legality() -> None:
    ring = adj.bare()
    assert len(ring) == 64
    theta = adj.fit(ring)
    assert theta.shape == (2 + 2 * adj.INSIDE,)
    pts = adj.rounded(theta)
    assert len(pts) == 64
    assert geometry.check(adj.TASK, pts) is None

    # Collapsing thickness gets repaired by project() to at least THINNEST.
    collapsed = theta.copy()
    collapsed[2:] = 0.0
    projected = adj.project(collapsed)
    heights = projected[2 : 2 + adj.INSIDE] + projected[2 + adj.INSIDE :]
    assert np.all(heights >= adj.THINNEST - 1e-12)


def test_chain_rule_matches_finite_difference_on_outline() -> None:
    theta = adj.fit(adj.best_known())
    rng = np.random.default_rng(7)
    weights = rng.normal(size=(64, 2))
    grad = adj.chain_rule(weights)
    eps = 1e-6
    for idx in (0, 1, 5, 40):
        plus, minus = theta.copy(), theta.copy()
        plus[idx] += eps
        minus[idx] -= eps
        fd = ((np.asarray(adj.outline(plus)) - np.asarray(adj.outline(minus))) * weights).sum() / (2.0 * eps)
        assert np.isclose(grad[idx], fd, rtol=1e-6, atol=1e-8)


def test_smooth_and_settings_and_corner_helpers() -> None:
    noisy = np.array([(-1.0) ** k for k in range(adj.INSIDE)], dtype=float)
    smoothed = adj.smooth(noisy, 2.0)
    assert smoothed.shape == noisy.shape
    assert np.linalg.norm(np.diff(smoothed)) < np.linalg.norm(np.diff(noisy))

    parsed = drag_floor.settings(["steps=12", "step=0.05", "hours=1.5"])
    assert parsed["steps"] == 12
    assert np.isclose(parsed["step"], 0.05)
    assert np.isclose(parsed["hours"], 1.5)

    square = [[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [0.0, -1.0]]
    assert np.isclose(rep.corner(square, 0), 90.0, atol=1e-9)


def _assert_json_close(actual: Any, expected: Any) -> None:
    if isinstance(expected, dict):
        assert isinstance(actual, dict) and set(actual) == set(expected)
        for key, value in expected.items():
            _assert_json_close(actual[key], value)
    elif isinstance(expected, list):
        assert isinstance(actual, list) and len(actual) == len(expected)
        for a_item, e_item in zip(actual, expected, strict=True):
            _assert_json_close(a_item, e_item)
    elif isinstance(expected, float):
        assert isinstance(actual, (int, float))
        assert math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-12)
    else:
        assert actual == expected


def test_summary_cli_reproduces_recorded_drag_floor_summary() -> None:
    expected = json.loads((ROOT / "results" / "drag_floor" / "summary.json").read_text(encoding="utf-8"))
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "drag_floor.py"), "summary", str(ROOT / "results" / "drag_floor")],
        check=True,
        capture_output=True,
        text=True,
    )
    actual = json.loads(proc.stdout)
    _assert_json_close(actual, expected)
