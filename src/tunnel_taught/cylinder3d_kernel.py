# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""D3Q19 lattice constants, Bouzidi curved cylinder geometry, and Warp time-step kernel."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import warp as wp

Real = wp.float64
vec19 = wp.types.vector(length=19, dtype=Real)
vec19i = wp.types.vector(length=19, dtype=wp.int32)
vec9i = wp.types.vector(length=9, dtype=wp.int32)

# D3Q19. Rest, six faces, twelve edges. Opposite index sends a population back the way it came.
CX_H = (0, 1, -1, 0, 0, 0, 0, 1, -1, 1, -1, 1, -1, 1, -1, 0, 0, 0, 0)
CY_H = (0, 0, 0, 1, -1, 0, 0, 1, 1, -1, -1, 0, 0, 0, 0, 1, -1, 1, -1)
CZ_H = (0, 0, 0, 0, 0, 1, -1, 0, 0, 0, 0, 1, 1, -1, -1, 1, 1, -1, -1)
OPP_H = (0, 2, 1, 4, 3, 6, 5, 10, 9, 8, 7, 14, 13, 12, 11, 18, 17, 16, 15)
W_H = (1.0 / 3.0,) + (1.0 / 18.0,) * 6 + (1.0 / 36.0,) * 12
# Even/odd pairs. The first of each pair is the one whose velocity is stored in PA.
PA_H = (1, 3, 5, 7, 8, 11, 12, 15, 16)
PO_H = (2, 4, 6, 10, 9, 14, 13, 18, 17)

CX = wp.constant(vec19i(*CX_H))
CY = wp.constant(vec19i(*CY_H))
CZ = wp.constant(vec19i(*CZ_H))
OPP = wp.constant(vec19i(*OPP_H))
W = wp.constant(vec19(*W_H))
PA = wp.constant(vec9i(*PA_H))
PO = wp.constant(vec9i(*PO_H))

# Integer force sums, same idea as the 2D tunnel: the total does not depend on thread order.
FORCE_BITS = 40
FORCE_SCALE = wp.constant(wp.float64(2.0**FORCE_BITS))
FLUID, CYLINDER = 0, 1

LENGTH = 2.5
HEIGHT = 0.41
DIAMETER = 0.1
RADIUS = 0.05
CENTER_X = 0.5
CENTER_Y = 0.2


def lattice_ok() -> bool:
    """The velocity set is D3Q19: weights sum to one, and every link has its opposite."""
    if not math.isclose(sum(W_H), 1.0, rel_tol=0.0, abs_tol=1e-15):
        return False
    for q, opposite in enumerate(OPP_H):
        if CX_H[q] + CX_H[opposite] or CY_H[q] + CY_H[opposite] or CZ_H[q] + CZ_H[opposite]:
            return False
        if OPP_H[opposite] != q:
            return False
    return True


@wp.kernel(enable_backward=False)
def step(
    src: wp.array4d[Real],
    solid: wp.array3d[wp.uint8],
    inlet: wp.array2d[Real],
    ramp: wp.array[Real],
    wall: wp.array4d[Real],
    om_p: wp.array[Real],
    om_m: wp.array[Real],
    clip: Real,
    t: int,
    dst: wp.array4d[Real],
    force: wp.array2d[wp.int64],
    unstable: wp.array[wp.int32],
):
    """Stream, Zou-He inlet and outlet, two-relaxation-time collision, momentum-exchange force."""
    i, j, k = wp.tid()
    if solid[i, j, k] == wp.uint8(CYLINDER):
        return
    nx = src.shape[1]
    ny = src.shape[2]
    nz = src.shape[3]
    h = vec19()
    fx = Real(0.0)
    fy = Real(0.0)
    fz = Real(0.0)
    for q in range(19):
        if q == 0:
            h[0] = src[0, i, j, k]
        else:
            o = OPP[q]
            ii = i - CX[q]
            jj = j - CY[q]
            kk = k - CZ[q]
            outside = ii < 0 or ii >= nx or jj < 0 or jj >= ny or kk < 0 or kk >= nz
            qw = wall[o, i, j, k]
            if qw > Real(0.0) and (not outside or qw <= Real(0.5)):
                # Bouzidi: q is the fraction of the link from this cell to the cylinder.
                # q = 1/2 is halfway bounce-back. The momentum is the same exchange as the 2D tunnel.
                out = src[o, i, j, k]
                if qw < Real(0.5):
                    bi = i + CX[q]
                    bj = j + CY[q]
                    bk = k + CZ[q]
                    if bi >= 0 and bi < nx and bj >= 0 and bj < ny and bk >= 0 and bk < nz:
                        behind = src[o, bi, bj, bk]
                        guessed = Real(2.0) * qw * out + (Real(1.0) - Real(2.0) * qw) * behind
                    else:
                        guessed = out
                else:
                    guessed = (out + (Real(2.0) * qw - Real(1.0)) * src[q, i, j, k]) / (Real(2.0) * qw)
                # clip >= 1 replaces a negative extrapolation with halfway bounce-back.
                h[q] = guessed if guessed >= Real(0.0) or clip < Real(0.5) else out
                # Same exchange as the 2D tunnel, which stores populations as the distance from the rest
                # weight. The weight part is kept out: on this grid it is as large as the physical lift.
                fx += Real(CX[o]) * (out - W[o] + h[q] - W[q])
                fy += Real(CY[o]) * (out - W[o] + h[q] - W[q])
                fz += Real(CZ[o]) * (out - W[o] + h[q] - W[q])
            else:
                hit = outside
                if not outside:
                    hit = solid[ii, jj, kk] == wp.uint8(CYLINDER)
                if hit:
                    h[q] = src[o, i, j, k]
                else:
                    h[q] = src[q, ii, jj, kk]
    if i == 0:
        # Fixed velocity. Transverse speed is zero; the correction removes the momentum the
        # streamed populations still carry in y and z.
        ux = inlet[j, k] * ramp[0]
        rho_in = (
            h[0] + h[3] + h[4] + h[5] + h[6] + h[15] + h[16] + h[17] + h[18]
            + Real(2.0) * (h[2] + h[8] + h[10] + h[12] + h[14])
        ) / (Real(1.0) - ux)
        dy = -Real(0.5) * (h[3] - h[4] + h[15] + h[17] - h[16] - h[18])
        dz = -Real(0.5) * (h[5] - h[6] + h[15] + h[16] - h[17] - h[18])
        h[1] = h[2] + rho_in * ux / Real(3.0)
        h[7] = h[10] + rho_in * ux / Real(6.0) + dy
        h[9] = h[8] + rho_in * ux / Real(6.0) - dy
        h[11] = h[14] + rho_in * ux / Real(6.0) + dz
        h[13] = h[12] + rho_in * ux / Real(6.0) - dz
    if i == nx - 1:
        # Fixed density 1. The transverse velocity is whatever the bounced node already had,
        # so a wake is not forced back to zero at the outlet.
        rho_b = Real(0.0)
        jy = Real(0.0)
        jz = Real(0.0)
        for q in range(19):
            rho_b += h[q]
            jy += Real(CY[q]) * h[q]
            jz += Real(CZ[q]) * h[q]
        uy_o = jy / rho_b
        uz_o = jz / rho_b
        rho_out = Real(1.0)
        ux_o = (
            h[0] + h[3] + h[4] + h[5] + h[6] + h[15] + h[16] + h[17] + h[18]
            + Real(2.0) * (h[1] + h[7] + h[9] + h[11] + h[13])
        ) - rho_out
        ey = Real(0.5) * rho_out * uy_o - Real(0.5) * (h[3] - h[4] + h[15] + h[17] - h[16] - h[18])
        ez = Real(0.5) * rho_out * uz_o - Real(0.5) * (h[5] - h[6] + h[15] + h[16] - h[17] - h[18])
        h[2] = h[1] - rho_out * ux_o / Real(3.0)
        h[8] = h[9] - rho_out * ux_o / Real(6.0) + ey
        h[10] = h[7] - rho_out * ux_o / Real(6.0) - ey
        h[12] = h[13] - rho_out * ux_o / Real(6.0) + ez
        h[14] = h[11] - rho_out * ux_o / Real(6.0) - ez
    rho = Real(0.0)
    jx = Real(0.0)
    jy2 = Real(0.0)
    jz2 = Real(0.0)
    for q in range(19):
        rho += h[q]
        jx += Real(CX[q]) * h[q]
        jy2 += Real(CY[q]) * h[q]
        jz2 += Real(CZ[q]) * h[q]
    if rho < Real(0.2) or rho > Real(5.0):
        unstable[0] = 1
        for q in range(19):
            dst[q, i, j, k] = W[q]
    else:
        inv = Real(1.0) / rho
        ux = jx * inv
        uy = jy2 * inv
        uz = jz2 * inv
        usq = ux * ux + uy * uy + uz * uz
        if usq > Real(0.25):
            unstable[0] = 1
        even_rate = om_p[i]
        odd_rate = om_m[i]
        dst[0, i, j, k] = h[0] - even_rate * (h[0] - W[0] * rho * (Real(1.0) - Real(1.5) * usq))
        for p in range(9):
            a = PA[p]
            o = PO[p]
            cu = Real(3.0) * (Real(CX[a]) * ux + Real(CY[a]) * uy + Real(CZ[a]) * uz)
            feq_a = W[a] * rho * (Real(1.0) + cu + Real(0.5) * cu * cu - Real(1.5) * usq)
            feq_o = W[o] * rho * (Real(1.0) - cu + Real(0.5) * cu * cu - Real(1.5) * usq)
            even = even_rate * (Real(0.5) * (h[a] + h[o]) - Real(0.5) * (feq_a + feq_o))
            odd = odd_rate * (Real(0.5) * (h[a] - h[o]) - Real(0.5) * (feq_a - feq_o))
            dst[a, i, j, k] = h[a] - even - odd
            dst[o, i, j, k] = h[o] - even + odd
        if wp.abs(fx) >= Real(1.0e6) or wp.abs(fy) >= Real(1.0e6) or wp.abs(fz) >= Real(1.0e6):
            unstable[0] = 1
        else:
            wp.atomic_add(force, t, 0, wp.int64(wp.float64(fx) * FORCE_SCALE))
            wp.atomic_add(force, t, 1, wp.int64(wp.float64(fy) * FORCE_SCALE))
            wp.atomic_add(force, t, 2, wp.int64(wp.float64(fz) * FORCE_SCALE))


def cylinder_wall(nx: int, ny: int, nz: int, dx: float) -> tuple[np.ndarray, np.ndarray]:
    """Solid mask and Bouzidi fractions for the round cylinder.

    ``wall[direction, i, j, k]`` is the fraction of that lattice link from the cell centre to the
    surface, or 0 when the link does not meet the cylinder. A fraction below 1/2 is raised to 1/2
    when the node further from the wall is not fluid, which is the 2D fallback.
    """
    x = (np.arange(nx) + 0.5) * dx
    y = (np.arange(ny) + 0.5) * dx
    ox = x[:, None] - CENTER_X
    oy = y[None, :] - CENTER_Y
    inside = ox * ox + oy * oy <= RADIUS * RADIUS
    wall = np.zeros((19, nx, ny), dtype=np.float64)
    for direction in range(1, 19):
        cx, cy = CX_H[direction], CY_H[direction]
        span = cx * cx + cy * cy
        if span == 0:
            continue
        a = (dx * dx) * span
        b = 2.0 * dx * (ox * cx + oy * cy)
        c = ox * ox + oy * oy - RADIUS * RADIUS
        disc = b * b - 4.0 * a * c
        root = np.sqrt(np.maximum(disc, 0.0))
        t1 = (-b - root) / (2.0 * a)
        t2 = (-b + root) / (2.0 * a)

        def on_link(t: np.ndarray) -> np.ndarray:
            return (t > 1.0e-6) & (t <= 1.0)

        distance = np.where(on_link(t1), t1, np.where(on_link(t2), t2, 0.0))
        both = on_link(t1) & on_link(t2)
        distance = np.where(both, np.minimum(t1, t2), distance)
        distance = np.where((~inside) & (disc >= 0.0), distance, 0.0)
        close = (distance > 0.0) & (distance < 0.5)
        behind_i = np.clip(np.arange(nx)[:, None] - cx, 0, nx - 1)
        behind_j = np.clip(np.arange(ny)[None, :] - cy, 0, ny - 1)
        behind_ok = (
            (np.arange(nx)[:, None] - cx >= 0)
            & (np.arange(nx)[:, None] - cx < nx)
            & (np.arange(ny)[None, :] - cy >= 0)
            & (np.arange(ny)[None, :] - cy < ny)
            & ~inside[behind_i, behind_j]
        )
        distance = np.where(close & ~behind_ok, 0.5, distance)
        wall[direction] = distance
    solid = np.repeat(inside[:, :, None], nz, axis=2).astype(np.uint8)
    full = np.repeat(wall[:, :, :, None], nz, axis=3)
    # A link with a z-component reads the node one step off the end plane. That node does not
    # exist, so the fraction is raised to 1/2, which is halfway bounce-back and needs no neighbour.
    for direction, cz in enumerate(CZ_H):
        if cz == 0:
            continue
        end = 0 if cz > 0 else nz - 1
        plane = full[direction, :, :, end]
        full[direction, :, :, end] = np.where((plane > 0.0) & (plane < 0.5), 0.5, plane)
    return full, solid


def channel_grid(cells_across_diameter: int) -> dict[str, Any]:
    """Cells for the benchmark channel. The height is exact; the diameter is about ``cells_across_diameter``."""
    if cells_across_diameter < 4:
        raise ValueError("need at least 4 cells across the diameter")
    ny = max(8, int(round(HEIGHT / (DIAMETER / cells_across_diameter))))
    dx = HEIGHT / ny
    nx = int(round(LENGTH / dx))
    nz = ny
    wall, solid = cylinder_wall(nx, ny, nz, dx)
    return {
        "nx": nx,
        "ny": ny,
        "nz": nz,
        "dx": dx,
        "solid": solid,
        "cells_across_diameter": DIAMETER / dx,
        "wall": wall,
        "length": nx * dx,
        "height": ny * dx,
        "depth": nz * dx,
    }
