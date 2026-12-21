# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""A family of smooth closed outlines described by a handful of numbers.

The optimiser baselines and the training data search in this family. It is the
class-shape form used for aerofoils (Kulfan 2008): a class function fixes how the
nose and tail close, a short Bernstein series shapes everything in between. A few
numbers therefore always give a valid outline, which a list of free vertices does not.
"""
from math import comb

import numpy as np

SERIES = 4          # Bernstein terms per side: enough for one bump and one hollow, few enough to search
PARAMETERS = 4 + 2 * SERIES


def outline(params: np.ndarray, y_max: float, vertices: int = 64) -> list[list[float]]:
    """Turn a parameter vector into polygon vertices, counter-clockwise from the tail.

    params = [nose x, tail x, nose exponent, tail exponent, upper series..., lower series...].
    Exponent 0.5 gives a round end, 1.0 a wedge. Lengths are in cargo diameters.
    """
    nose, tail, n1, n2 = params[:4]
    upper, lower = params[4:4 + SERIES], params[4 + SERIES:]
    chord = tail - nose
    top = vertices // 2 + 1                                       # both ends belong to the upper side
    # Cosine spacing puts more vertices where the outline curves most, at nose and tail.
    psi_up = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, top)))                    # tail to nose
    psi_low = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, vertices - top + 2)))[1:-1]   # nose to tail, ends left out

    def half_thickness(psi: np.ndarray, series: np.ndarray) -> np.ndarray:
        shape = sum(a * comb(SERIES - 1, k) * psi**k * (1.0 - psi) ** (SERIES - 1 - k) for k, a in enumerate(series))
        return np.minimum(chord * psi**n1 * (1.0 - psi) ** n2 * shape, y_max)

    xs = np.concatenate([nose + chord * psi_up, nose + chord * psi_low])
    ys = np.concatenate([half_thickness(psi_up, upper), -half_thickness(psi_low, lower)])
    return [[round(float(x), 4), round(float(y), 4)] for x, y in zip(xs, ys, strict=True)]


def bounds(x_min: float, x_max: float) -> tuple[np.ndarray, np.ndarray]:
    """Search box for the parameters, given the build box of a task."""
    low = np.array([x_min, 0.3, 0.4, 0.5] + [0.0] * (PARAMETERS - 4))
    high = np.array([-0.3, x_max, 1.2, 1.5] + [1.0] * (PARAMETERS - 4))
    return low, high


def mirror(params: np.ndarray) -> np.ndarray:
    """Copy the upper side onto the lower one: the right family when cargo and wind are symmetric."""
    out = np.array(params, dtype=float)
    out[4 + SERIES:] = out[4:4 + SERIES]
    return out
