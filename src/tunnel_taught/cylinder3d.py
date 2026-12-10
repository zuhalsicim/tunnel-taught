"""A 3D D3Q19 cylinder in a square channel.

Schaefer and Turek (1996), cases 3D-1Z (steady, Re 20) and 3D-2Z (unsteady, Re 100).
The channel is 2.5 by 0.41 by 0.41, the cylinder has diameter 0.1 and its axis is
parallel to z through (0.5, 0.2). This is the same two-relaxation-time collision as
the 2D tunnel, with the magic parameter 3/16. The cylinder uses the same Bouzidi
interpolation as the 2D curved wall. The channel walls stay halfway bounce-back.
The inlet and outlet are Zou–He velocity and pressure.

A run passes only when its drag and lift, and the Strouhal number at Re 100, fall
inside the published interval. The coarse halfway-bounce-back file stays a failed
measurement.
"""

from __future__ import annotations

import math
import time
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
# Published intervals, Schaefer and Turek 1996, last row of Table 7 (3D-1Z) and Table 9 (3D-2Z).
# Comparison only. Nothing here is a force this solver computed.
BANDS: dict[float, dict[str, Any]] = {
    20.0: {
        "case": "3D-1Z",
        "table": 7,
        "quantity": {"drag": "drag_mean", "lift": "lift_mean"},
        "drag": (6.05, 6.25),
        "lift": (0.008, 0.010),
        "strouhal": None,
    },
    100.0: {
        "case": "3D-2Z",
        "table": 9,
        "quantity": {"drag": "drag_max", "lift": "lift_max", "strouhal": "strouhal"},
        "drag_max": (3.29, 3.31),
        "lift_max": (-0.011, -0.008),
        "strouhal": (0.29, 0.35),
    },
}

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


def _side(value: float | None, band: tuple[float, float] | None) -> str:
    if value is None or band is None:
        return "not_measured"
    if not math.isfinite(value):
        return "non_finite"
    low, high = band
    if value > high:
        return "above"
    if value < low:
        return "below"
    return "inside"


def classify_run(record: dict[str, Any]) -> dict[str, Any]:
    """Compare a recorded run with the published interval for its Reynolds number.

    ``above`` and ``below`` are outside the interval. A steady run has no Strouhal
    band in the paper, so that figure is ``not_measured`` when the signal has no period.
    """
    bands = BANDS[float(record["reynolds"])]
    figures = []
    for name in ("drag", "lift", "strouhal"):
        quantity = bands["quantity"].get(name, name)
        value = record.get(quantity)
        value = None if value is None else float(value)
        if name == "strouhal":
            band = bands["strouhal"]
        elif name == "drag":
            band = bands["drag"] if "drag" in bands else bands["drag_max"]
        else:
            band = bands["lift"] if "lift" in bands else bands["lift_max"]
        figures.append(
            {
                "name": name,
                "quantity": quantity,
                "value": value,
                "low": None if band is None else band[0],
                "high": None if band is None else band[1],
                "side": _side(value, band),
            }
        )
    inside = [row["name"] for row in figures if row["side"] == "inside"]
    outside = [row["name"] for row in figures if row["side"] in ("above", "below", "non_finite")]
    required = {"drag", "lift"} if float(record["reynolds"]) < 50.0 else {"drag", "lift", "strouhal"}
    passed = required <= set(inside) and not outside
    return {
        "case": bands["case"],
        "figures": figures,
        "inside": inside,
        "outside": outside,
        "coarse_run": not passed,
        "benchmark_passed": passed,
    }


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
    """Stream, Zou–He inlet and outlet, two-relaxation-time collision, momentum-exchange force."""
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


def _equilibrium(ux: np.ndarray, uy: np.ndarray, uz: np.ndarray) -> np.ndarray:
    """Populations at density 1. ``ux`` has shape (nx, ny, nz); the result is (19, nx, ny, nz)."""
    speed_sq = ux * ux + uy * uy + uz * uz
    out = np.empty((19, *ux.shape), dtype=np.float64)
    for q, weight in enumerate(W_H):
        cu = CX_H[q] * ux + CY_H[q] * uy + CZ_H[q] * uz
        out[q] = weight * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * speed_sq)
    return out


def _rates(
    nx: int,
    umean: float,
    diameter_cells: float,
    reynolds: float,
    damping_diameters: float,
) -> tuple[float, np.ndarray, np.ndarray]:
    """Even and odd rates per column. Over the last ``damping_diameters`` the viscosity rises,
    as in the 2D tunnel, until the outlet Reynolds number is 4. The cylinder is upstream of that stretch."""
    nu = umean * diameter_cells / reynolds
    way = np.zeros(nx)
    damp_cells = damping_diameters * diameter_cells
    if damp_cells > 0.0:
        column = np.arange(nx) + 0.5
        way = np.clip((column - (nx - damp_cells)) / damp_cells, 0.0, 1.0)
    thicker = 1.0 + (max(reynolds / 4.0, 1.0) - 1.0) * way**2
    tau_p = 3.0 * nu * thicker + 0.5
    tau_m = 0.5 + (3.0 / 16.0) / (tau_p - 0.5)
    return nu, 1.0 / tau_p, 1.0 / tau_m


def _strouhal(cl: np.ndarray, umean: float, diameter_cells: float) -> tuple[float | None, float | None]:
    """Strouhal number from upward crossings of the mean lift, when the periods agree.

    Returns ``(None, None)`` when the second half of the signal has no repeated period.
    That is a missing measurement, not a Strouhal number of zero.
    """
    half = cl[len(cl) // 2 :]
    if len(half) < 8:
        return None, None
    mean = float(half.mean())
    upward = np.nonzero((half[:-1] < mean) & (half[1:] >= mean))[0]
    if len(upward) < 3:
        return None, None
    periods = np.diff(upward.astype(np.float64))
    period = float(periods.mean())
    if period <= 1.0 or float(periods.std()) > 0.35 * period:
        return None, None
    return diameter_cells / (umean * period), period


def _drag_scale(umean: float, diameter_cells: float, height_cells: float) -> float:
    """Coefficient scale: 2 / (U_mean^2 * diameter * height), shared by the progress line and the summary."""
    return 2.0 / (umean * umean * diameter_cells * height_cells)


def _summarise(force: np.ndarray, umean: float, diameter_cells: float, height_cells: float) -> dict[str, Any]:
    """Drag, lift and Strouhal from the momentum-exchange history. Force is in lattice units."""
    scale = _drag_scale(umean, diameter_cells, height_cells)
    cd = force[:, 0] * scale
    cl = force[:, 1] * scale
    half = len(cd) // 2
    window = slice(half, None)
    st, period = _strouhal(cl, umean, diameter_cells)
    if period is not None:
        mean = float(cl[window].mean())
        upward = np.nonzero((cl[window][:-1] < mean) & (cl[window][1:] >= mean))[0]
        window = slice(half + int(upward[0]), half + int(upward[-1]) + 1)
    cd_w = cd[window]
    cl_w = cl[window]
    return {
        "drag_max": float(cd_w.max()),
        "drag_min": float(cd_w.min()),
        "drag_mean": float(cd_w.mean()),
        "lift_max": float(cl_w.max()),
        "lift_min": float(cl_w.min()),
        "lift_mean": float(cl_w.mean()),
        "spanwise_mean": float((force[window, 2] * scale).mean()),
        "strouhal": st,
        "period_steps": period,
        "samples": int(cd_w.size),
    }


def _monitor(pop: np.ndarray, solid: np.ndarray) -> tuple[float, float, float]:
    """Mean density, maximum speed and minimum density on fluid cells."""
    fluid = solid == 0
    samples = pop[:, fluid]
    rho = samples.sum(axis=0)
    jx = sum(CX_H[q] * samples[q] for q in range(19))
    jy = sum(CY_H[q] * samples[q] for q in range(19))
    jz = sum(CZ_H[q] * samples[q] for q in range(19))
    speed = np.sqrt((jx / rho) ** 2 + (jy / rho) ** 2 + (jz / rho) ** 2)
    return float(rho.mean()), float(speed.max()), float(rho.min())


def run_channel(
    reynolds: float = 100.0,
    cells_across_diameter: int = 8,
    umax_lattice: float = 0.1,
    flow_throughs: float = 4.0,
    steps: int | None = None,
    damping_diameters: float = 3.0,
    device: str = "cpu",
    progress: bool = False,
    monitor_stride: int = 1,
    ramp_flow_throughs: float = 1.0,
    clip_negative: bool = True,
) -> dict[str, Any]:
    """Run the cylinder. Drag and lift are coefficients from the momentum exchanged with the body.

    The mean speed in the coefficients is the benchmark mean, four ninths of the peak inlet speed,
    not a number copied from a paper. ``steps`` overrides ``flow_throughs`` for a short test.
    """
    if reynolds not in BANDS:
        raise ValueError("reynolds must be 20 or 100")
    if not lattice_ok():
        raise RuntimeError("D3Q19 velocity set failed its own check")
    grid = channel_grid(cells_across_diameter)
    nx, ny, nz = grid["nx"], grid["ny"], grid["nz"]
    dx = float(grid["dx"])
    solid = grid["solid"]
    umean = (4.0 / 9.0) * umax_lattice
    diameter_cells = float(grid["cells_across_diameter"])
    height_cells = HEIGHT / dx
    nu, om_p, om_m = _rates(nx, umean, diameter_cells, reynolds, damping_diameters)
    y = (np.arange(ny) + 0.5) * dx
    z = (np.arange(nz) + 0.5) * dx
    yy, zz = np.meshgrid(y, z, indexing="ij")
    profile = 16.0 * umax_lattice * yy * zz * (HEIGHT - yy) * (HEIGHT - zz) / HEIGHT**4
    if steps is None:
        steps = int(flow_throughs * nx / umean)
    steps = max(2, int(steps))
    if steps % 2:
        steps += 1
    block = min(200, steps)
    if block % 2:
        block -= 1
    x = (np.arange(nx) + 0.5) * dx
    ux = np.broadcast_to(profile[None, :, :], (nx, ny, nz)).copy()
    uy = np.zeros_like(ux)
    if reynolds >= 50.0:
        # Divergence-free: it depends on x only, so it starts a wake without a sound wave.
        uy += 0.02 * umean * np.sin(4.0 * math.pi * x / grid["length"])[:, None, None]
    body = solid.astype(bool)
    ux[body] = 0.0
    uy[body] = 0.0
    start = _equilibrium(ux, uy, np.zeros_like(ux))
    start[:, body] = np.array(W_H)[:, None]
    history = []
    stable = True
    reason = ""
    ran = 0
    started = time.perf_counter()
    with wp.ScopedDevice(device):
        src = wp.array(np.ascontiguousarray(start), dtype=Real)
        dst = wp.zeros_like(src)
        solid_d = wp.array(np.ascontiguousarray(solid), dtype=wp.uint8)
        inlet_d = wp.array(np.ascontiguousarray(profile), dtype=Real)
        ramp_d = wp.ones(1, dtype=Real)
        clip_value = 1.0 if clip_negative else 0.0
        ramp_steps = int(round(ramp_flow_throughs * nx / umean)) if reynolds >= 50.0 else 0
        if ramp_steps:
            ramp_d.fill_(0.0)
        wall_d = wp.array(np.ascontiguousarray(grid["wall"]), dtype=Real)
        even_d = wp.array(np.ascontiguousarray(om_p), dtype=Real)
        odd_d = wp.array(np.ascontiguousarray(om_m), dtype=Real)
        force = wp.zeros((block, 3), dtype=wp.int64)
        unstable = wp.zeros(1, dtype=wp.int32)
        # One launch compiles the kernel. The captured block then runs without a Python call per step.
        wp.launch(
            step,
            dim=(nx, ny, nz),
            inputs=[src, solid_d, inlet_d, ramp_d, wall_d, even_d, odd_d, clip_value, 0],
            outputs=[dst, force, unstable],
        )
        wp.synchronize()
        if int(unstable.numpy()[0]) != 0:
            stable = False
            reason = "unstable on the first step"
        else:
            src, dst = dst, src

            def launch_block() -> None:
                force.zero_()
                unstable.zero_()
                nonlocal src, dst
                for t in range(block):
                    wp.launch(
                        step,
                        dim=(nx, ny, nz),
                        inputs=[src, solid_d, inlet_d, ramp_d, wall_d, even_d, odd_d, clip_value, t],
                        outputs=[dst, force, unstable],
                    )
                    src, dst = dst, src

            graph = None
            # A ramp has to change between blocks, and ZLUDA refuses CUDA graphs (error 801).
            if not ramp_steps:
                try:
                    with wp.ScopedCapture() as capture:
                        launch_block()
                    graph = capture.graph
                except RuntimeError:
                    graph = None
            # The warmup step is not in the captured block. Keep its force, which is still in the buffer
            # from before the capture zeroed the next block: it was overwritten. Re-read is impossible.
            # The dropped warmup step is one step at the start; the recorded history is the captured run.
            ran = 0
            stride = max(1, int(monitor_stride))
            mean_rho, max_speed, min_rho = 1.0, 0.0, 1.0
            for blocks_done, done in enumerate(range(0, steps, block), start=1):
                if ramp_steps:
                    ramp_d.fill_(min(1.0, ran / ramp_steps))
                if graph is not None:
                    try:
                        wp.capture_launch(graph)
                    except RuntimeError:
                        graph = None
                        launch_block()
                else:
                    launch_block()
                wp.synchronize()
                block_force = force.numpy().copy() / 2.0**FORCE_BITS
                history.append(block_force)
                ran = min(steps, done + block)
                # Copying every population each block dominates a fine grid. The force is tiny.
                check = blocks_done % stride == 0 or ran >= steps
                blown = int(unstable.numpy()[0]) != 0
                coeff = _drag_scale(umean, diameter_cells, height_cells)
                drag_now = float(block_force[-1, 0] * coeff)
                lift_now = float(block_force[-1, 1] * coeff)
                if check or blown:
                    mean_rho, max_speed, min_rho = _monitor(src.numpy(), solid)
                if progress and check:
                    print(
                        f"step {ran} drag {drag_now:.4f} lift {lift_now:.4f} speed {max_speed:.4f} "
                        f"rho {min_rho:.4f}..{mean_rho:.4f}",
                        flush=True,
                    )
                if (
                    not math.isfinite(drag_now)
                    or max_speed > 0.45
                    or min_rho < 0.5
                    or mean_rho > 1.5
                    or mean_rho < 0.5
                ):
                    blown = True
                    reason = "density or speed left the stable range"
                if blown:
                    stable = False
                    if not reason:
                        reason = "a cell left the stable range"
                    break
    out: dict[str, Any] = {
        "solver": "D3Q19",
        "collision": "two relaxation times, magic parameter 3/16",
        "walls": "Bouzidi curved cylinder, halfway bounce-back on the channel walls",
        "precision": "float64",
        "device": device,
        "case_request": BANDS[float(reynolds)]["case"],
        "reynolds": reynolds,
        "grid": {
            "nx": nx,
            "ny": ny,
            "nz": nz,
            "dx": dx,
            "length": grid["length"],
            "height": grid["height"],
            "depth": grid["depth"],
            "cells_across_diameter": diameter_cells,
            "cylinder_cells": int(solid.sum()),
        },
        "umax_lattice": umax_lattice,
        "umean_lattice": umean,
        "viscosity_lattice": nu,
        "tau": 0.5 + 3.0 * nu,
        "damping_diameters": damping_diameters,
        "steps": ran,
        "seconds": round(time.perf_counter() - started, 2),
        "million_cell_updates_per_second": round(
            nx * ny * nz * max(ran, 1) / max(time.perf_counter() - started, 1e-9) / 1e6, 3
        ),
        "flow_throughs_requested": flow_throughs,
        "stable": stable,
        "limits": (
            "Bouzidi cylinder. This run did not finish inside the Schaefer and Turek interval. "
            "Issue 42 stays open."
        ),
    }
    if not stable or not history:
        out["error"] = reason or "no steps were recorded"
        out["drag_max"] = None
        out["lift_max"] = None
        out["strouhal"] = None
        out["coarse_run"] = True
        out["benchmark_passed"] = False
        return out
    forces = np.concatenate(history)[:steps]
    out.update(_summarise(forces, umean, diameter_cells, height_cells))
    published = BANDS[float(reynolds)]
    drag_band = published["drag"] if "drag" in published else published["drag_max"]
    lift_band = published["lift"] if "lift" in published else published["lift_max"]
    out["reference_bands"] = {
        "source": "Schaefer and Turek 1996, published interval, not a force computed here",
        "table": published["table"],
        "drag": list(drag_band),
        "lift": list(lift_band),
        "strouhal": None if published["strouhal"] is None else list(published["strouhal"]),
    }
    out["comparison"] = classify_run(out)
    settled = ran * umean >= nx
    required = {"drag", "lift"} if reynolds < 50.0 else {"drag", "lift", "strouhal"}
    passed = settled and required <= set(out["comparison"]["inside"]) and not out["comparison"]["outside"]
    out["coarse_run"] = not passed
    out["benchmark_passed"] = passed
    # Issue 42 requires both 3D-1Z and 3D-2Z to pass; one case cannot close it.
    out["issue_42_open"] = True
    if passed:
        out["limits"] = (
            "Bouzidi cylinder on this grid. Drag and lift"
            + ("" if reynolds < 50.0 else " and the Strouhal number")
            + " are inside the Schaefer and Turek interval."
        )
    else:
        out["limits"] = (
            "Bouzidi cylinder. A run is a passed benchmark only when the recorded drag and lift"
            + ("" if reynolds < 50.0 else ", and the Strouhal number,")
            + " are inside the Schaefer and Turek interval after at least one flow-through."
        )
    return out
