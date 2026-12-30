# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Build-your-own 2D Lattice-Boltzmann (D2Q9 TRT) wind tunnel in ~200 lines of Python + NumPy.

Companion script for docs/build-your-own-wind-tunnel.md. Zero physics frameworks: implements
D2Q9 equilibrium, two-relaxation-time (TRT) collision, outlet viscosity damping, streaming,
halfway bounce-back walls, Zou-He inlet/outlet boundaries, momentum-exchange drag, and PPM output.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

# D2Q9 lattice directions: 0=rest, 1=E, 2=N, 3=W, 4=S, 5=NE, 6=NW, 7=SW, 8=SE.
CX = np.array([0, 1, 0, -1, 0, 1, -1, -1, 1], dtype=np.int64)
CY = np.array([0, 0, 1, 0, -1, 1, 1, -1, -1], dtype=np.int64)
W = np.array([4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36], dtype=np.float64)
OPP = np.array([0, 3, 4, 1, 2, 7, 8, 5, 6], dtype=np.int64)


def equilibrium(rho: np.ndarray, ux: np.ndarray, uy: np.ndarray) -> np.ndarray:
    """Compute the 9 D2Q9 Maxwell-Boltzmann equilibrium populations for every grid cell."""
    u2 = ux * ux + uy * uy
    feq = np.empty((9, *rho.shape), dtype=np.float64)
    for i in range(9):
        cu = CX[i] * ux + CY[i] * uy
        feq[i] = W[i] * rho * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * u2)
    return feq


def cylinder_mask(nx: int, ny: int, cx: float, cy: float, radius: float) -> np.ndarray:
    """Boolean solid mask for a circular cargo cylinder."""
    y, x = np.ogrid[:ny, :nx]
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius * radius


def fairing_mask(nx: int, ny: int, cx: float, cy: float, radius: float) -> np.ndarray:
    """Circular cargo wrapped inside a teardrop nose-and-tail fairing of the same frontal height."""
    y, x = np.ogrid[:ny, :nx]
    dx = x - cx
    dy = np.abs(y - cy)
    cargo = dx * dx + dy * dy <= radius * radius
    nose_len = 1.4 * radius
    tail_len = 4.5 * radius
    nose = (dx >= -nose_len) & (dx <= 0.0) & ((dx / nose_len) ** 2 + (dy / radius) ** 2 <= 1.0)
    t = np.clip(dx / tail_len, 0.0, 1.0)
    tail = (dx >= 0.0) & (dx <= tail_len) & (dy <= radius * (1.0 - t))
    return cargo | nose | tail


def relaxation_rates(
    nx: int,
    diameter: float,
    reynolds: float,
    u_in: float,
    damping_diameters: float = 2.5,
    damping_reynolds: float = 4.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Per-column TRT relaxation rates with a quadratic viscosity sponge near the outlet."""
    way_in = np.clip((np.arange(nx) + 0.5 - nx) / (damping_diameters * diameter) + 1.0, 0.0, 1.0)
    thicker = 1.0 + (max(reynolds / damping_reynolds, 1.0) - 1.0) * (way_in**2)
    tau_plus = 3.0 * (u_in * diameter / reynolds) * thicker + 0.5
    # Magic parameter Lambda = (tau_plus - 0.5) * (tau_minus - 0.5) = 3/16 pins walls at mid-link.
    tau_minus = 0.5 + (3.0 / 16.0) / (tau_plus - 0.5)
    return 1.0 / tau_plus, 1.0 / tau_minus


def apply_zou_he_boundaries(f: np.ndarray, u_in: float) -> None:
    """Set fixed velocity (u_in, 0) at x=0 (inlet) and fixed density rho=1 at x=-1 (outlet)."""
    rho_in = (f[0, :, 0] + f[2, :, 0] + f[4, :, 0] + 2.0 * (f[3, :, 0] + f[6, :, 0] + f[7, :, 0])) / (1.0 - u_in)
    f[1, :, 0] = f[3, :, 0] + (2.0 / 3.0) * rho_in * u_in
    f[5, :, 0] = f[7, :, 0] - 0.5 * (f[2, :, 0] - f[4, :, 0]) + (1.0 / 6.0) * rho_in * u_in
    f[8, :, 0] = f[6, :, 0] + 0.5 * (f[2, :, 0] - f[4, :, 0]) + (1.0 / 6.0) * rho_in * u_in

    u_out = -1.0 + (f[0, :, -1] + f[2, :, -1] + f[4, :, -1] + 2.0 * (f[1, :, -1] + f[5, :, -1] + f[8, :, -1]))
    f[3, :, -1] = f[1, :, -1] - (2.0 / 3.0) * u_out
    f[6, :, -1] = f[8, :, -1] - 0.5 * (f[2, :, -1] - f[4, :, -1]) - (1.0 / 6.0) * u_out
    f[7, :, -1] = f[5, :, -1] + 0.5 * (f[2, :, -1] - f[4, :, -1]) - (1.0 / 6.0) * u_out


def simulate_tunnel(
    solid: np.ndarray,
    diameter: float,
    reynolds: float = 100.0,
    u_in: float = 0.06,
    steps: int = 1800,
    avg_window: int = 500,
) -> dict[str, object]:
    """Run the 2D D2Q9 TRT wind tunnel and return drag, lift, and final velocity field."""
    ny, nx = solid.shape
    omega_plus, omega_minus = relaxation_rates(nx, diameter, reynolds, u_in)

    fluid = ~solid
    rho = np.ones((ny, nx), dtype=np.float64)
    # Uniform inflow plus a 1% divergence-free transverse perturbation to trigger vortex shedding cleanly.
    ux = np.where(fluid, u_in, 0.0)
    side = 0.01 * u_in * np.sin(4.0 * math.pi * (np.arange(nx) + 0.5) / nx)
    uy = np.where(fluid, side[None, :], 0.0)
    f = equilibrium(rho, ux, uy)

    boundary_links: list[tuple[int, np.ndarray, np.ndarray]] = []
    for i in range(1, 9):
        nbr_solid = np.roll(solid, shift=(-int(CY[i]), -int(CX[i])), axis=(0, 1))
        ys, xs = np.nonzero(fluid & nbr_solid)
        if xs.size:
            boundary_links.append((i, ys, xs))

    cd_history: list[float] = []
    cl_history: list[float] = []
    denom = 0.5 * 1.0 * (u_in * u_in) * diameter
    op_3d = omega_plus[None, None, :]
    om_3d = omega_minus[None, None, :]

    for step in range(steps):
        # 1. Macroscopic density and velocity on fluid cells.
        rho = np.sum(f, axis=0)
        ux = np.sum(f * CX[:, None, None], axis=0) / rho
        uy = np.sum(f * CY[:, None, None], axis=0) / rho
        ux[solid] = 0.0
        uy[solid] = 0.0

        # 2. Two-Relaxation-Time (TRT) collision with outlet viscosity damping.
        feq = equilibrium(rho, ux, uy)
        f_plus = 0.5 * (f + f[OPP])
        f_minus = 0.5 * (f - f[OPP])
        feq_plus = 0.5 * (feq + feq[OPP])
        feq_minus = 0.5 * (feq - feq[OPP])
        f_post = f - op_3d * (f_plus - feq_plus) - om_3d * (f_minus - feq_minus)

        # 3. Streaming: every population moves one cell along (CX[i], CY[i]).
        f_next = np.empty_like(f_post)
        for i in range(9):
            f_next[i] = np.roll(f_post[i], shift=(int(CY[i]), int(CX[i])), axis=(0, 1))

        # 4. Halfway bounce-back on fluid-solid links + momentum-exchange force.
        fx = 0.0
        fy = 0.0
        for i, ys, xs in boundary_links:
            opp = int(OPP[i])
            pop = f_post[i, ys, xs]
            f_next[opp, ys, xs] = pop
            total_pop = float(np.sum(pop))
            fx += 2.0 * float(CX[i]) * total_pop
            fy += 2.0 * float(CY[i]) * total_pop

        # 5. Inlet velocity and outlet pressure (Zou-He) on x=0 and x=nx-1.
        apply_zou_he_boundaries(f_next, u_in)
        f = f_next

        if step >= steps - avg_window:
            cd_history.append(fx / denom)
            cl_history.append(fy / denom)

    speed = np.hypot(ux, uy)
    speed[solid] = 0.0
    cd = float(np.mean(cd_history))
    cl = float(np.mean(cl_history))
    if not (math.isfinite(cd) and math.isfinite(cl)):
        raise RuntimeError("Simulation diverged to non-finite drag or lift")
    return {"cd": cd, "cl": cl, "speed": speed, "solid": solid}


def verify_periodic_mass_conservation(nx: int = 32, ny: int = 24, steps: int = 50) -> float:
    """Verify that periodic D2Q9 TRT collision + streaming conserves total mass to machine precision."""
    rng = np.random.default_rng(7)
    rho = 1.0 + 0.02 * rng.standard_normal((ny, nx))
    ux = 0.03 * rng.standard_normal((ny, nx))
    uy = 0.03 * rng.standard_normal((ny, nx))
    f = equilibrium(rho, ux, uy)
    mass0 = float(np.sum(f))

    omega_plus = 1.0 / 0.65
    omega_minus = 1.0 / (0.5 + (3.0 / 16.0) / 0.15)
    for _ in range(steps):
        r = np.sum(f, axis=0)
        u_x = np.sum(f * CX[:, None, None], axis=0) / r
        u_y = np.sum(f * CY[:, None, None], axis=0) / r
        feq = equilibrium(r, u_x, u_y)
        f_post = (
            f
            - omega_plus * 0.5 * ((f + f[OPP]) - (feq + feq[OPP]))
            - omega_minus * 0.5 * ((f - f[OPP]) - (feq - feq[OPP]))
        )
        for i in range(9):
            f[i] = np.roll(f_post[i], shift=(int(CY[i]), int(CX[i])), axis=(0, 1))
    return abs(float(np.sum(f)) - mass0) / mass0


def write_ppm(path: Path, speed: np.ndarray, solid: np.ndarray, u_ref: float) -> None:
    """Save a zero-dependency binary PPM (P6) image of the velocity field and solid obstacle."""
    ny, nx = speed.shape
    norm = np.clip(speed / (1.5 * u_ref), 0.0, 1.0)
    rgb = np.empty((ny, nx, 3), dtype=np.uint8)
    rgb[..., 0] = (255.0 * np.clip(1.6 * norm - 0.3, 0.0, 1.0)).astype(np.uint8)
    rgb[..., 1] = (255.0 * np.clip(1.5 * (1.0 - np.abs(norm - 0.55)), 0.0, 1.0)).astype(np.uint8)
    rgb[..., 2] = (255.0 * np.clip(1.4 * (1.0 - norm), 0.15, 1.0)).astype(np.uint8)
    rgb[solid] = np.array([24, 24, 28], dtype=np.uint8)
    header = f"P6\n{nx} {ny}\n255\n".encode("ascii")
    path.write_bytes(header + rgb[::-1].tobytes())


def main() -> None:
    parser = argparse.ArgumentParser(description="From-scratch 2D Lattice-Boltzmann wind tunnel tutorial runner.")
    parser.add_argument("--steps", type=int, default=1800, help="Number of LBM time steps per shape.")
    parser.add_argument("--ppm", type=Path, default=None, help="Optional output path for the fairing wake PPM image.")
    args = parser.parse_args()

    nx, ny = 150, 80
    radius = 5.0
    diameter = 2.0 * radius
    cx, cy = 35.0, ny / 2.0

    mass_err = verify_periodic_mass_conservation()
    bare = simulate_tunnel(cylinder_mask(nx, ny, cx, cy, radius), diameter, steps=args.steps)
    fairing_a = simulate_tunnel(fairing_mask(nx, ny, cx, cy, radius), diameter, steps=args.steps)
    fairing_b = simulate_tunnel(fairing_mask(nx, ny, cx + 0.5, cy + 0.5, radius), diameter, steps=args.steps)

    cd_bare = float(bare["cd"])
    cd_fairing = float(fairing_a["cd"])
    cd_shifted = float(fairing_b["cd"])
    drop_pct = 100.0 * (1.0 - cd_fairing / cd_bare)
    shift_pct = 100.0 * abs(cd_shifted - cd_fairing) / cd_fairing

    print(f"Periodic mass conservation error (50 steps): {mass_err:.2e}")
    print(f"Bare cylinder drag (C_d):                    {cd_bare:.4f}")
    print(f"Streamlined fairing drag (C_d):              {cd_fairing:.4f} (-{drop_pct:.1f}%)")
    print(f"Same fairing shifted (+0.5, +0.5) cells:     {cd_shifted:.4f} (staircase spread {shift_pct:.1f}%)")

    if args.ppm is not None:
        write_ppm(args.ppm, fairing_a["speed"], fairing_a["solid"], 0.06)  # type: ignore[arg-type]
        print(f"Wrote wake image to {args.ppm}")


if __name__ == "__main__":
    main()
