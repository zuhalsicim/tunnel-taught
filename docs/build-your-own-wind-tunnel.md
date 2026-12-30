# Build Your Own 2D Wind Tunnel from Scratch in Python

This tutorial walks through building a working 2D fluid wind tunnel from scratch using only Python and NumPy (zero physics frameworks or CFD libraries). By the end, in about 200 lines of code, you will simulate airflow around a cylinder and a streamlined fairing, verify mass conservation to `1e-15`, compute aerodynamic drag directly from particle collisions, and save a wake image without Matplotlib.

Every code block below comes directly from the runnable companion script [`examples/lbm_from_scratch.py`](../examples/lbm_from_scratch.py).

## Why Lattice Boltzmann Instead of Navier-Stokes Grids?

Classic computational fluid dynamics discretizes pressure and velocity on a mesh and solves a global Poisson equation for pressure at every time step. The Lattice Boltzmann Method (LBM) takes a simpler, local route:

1. Each square grid cell stores nine numbers called **populations** (`f[0..8]`): how much fluid rests in the cell and how much streams to each of its eight neighbors.
2. Each step has two local operations: **collision** (pulling the nine populations toward local equilibrium) and **streaming** (moving each population one cell along its direction).
3. Density is the sum of the nine populations, and momentum is their weighted sum by direction.

For slow flows (Mach number around `0.10`), those two local rules recover the incompressible Navier-Stokes equations automatically, with no global linear solver.

## Step 1: The D2Q9 Lattice and Equilibrium

Start by defining the nine velocity vectors `(CX, CY)`, their lattice weights `W`, and each direction's opposite index `OPP`:

```python
import numpy as np

# 0=rest, 1=E, 2=N, 3=W, 4=S, 5=NE, 6=NW, 7=SW, 8=SE
CX = np.array([0, 1, 0, -1, 0, 1, -1, -1, 1], dtype=np.int64)
CY = np.array([0, 0, 1, 0, -1, 1, 1, -1, -1], dtype=np.int64)
W = np.array([4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36], dtype=np.float64)
OPP = np.array([0, 3, 4, 1, 2, 7, 8, 5, 6], dtype=np.int64)
```

Given macroscopic density `rho` and velocity `(ux, uy)` at every cell, the D2Q9 Maxwell-Boltzmann equilibrium distribution is a second-order expansion in velocity:

```python
def equilibrium(rho: np.ndarray, ux: np.ndarray, uy: np.ndarray) -> np.ndarray:
    """Compute the 9 D2Q9 Maxwell-Boltzmann equilibrium populations for every grid cell."""
    u2 = ux * ux + uy * uy
    feq = np.empty((9, *rho.shape), dtype=np.float64)
    for i in range(9):
        cu = CX[i] * ux + CY[i] * uy
        feq[i] = W[i] * rho * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * u2)
    return feq
```

Two sanity checks hold for any `rho`, `ux`, `uy`:
- `np.sum(feq, axis=0)` equals `rho`
- `np.sum(feq * CX[:, None, None], axis=0)` equals `rho * ux` (and identically for `CY` and `uy`)

## Step 2: Two-Relaxation-Time (TRT) Collision and Outlet Damping

Single-relaxation-time (BGK) collision uses one relaxation rate `omega = 1 / tau` where viscosity is `nu = (tau - 0.5) / 3`. At low viscosity (higher Reynolds numbers), plain BGK causes the effective wall location of a solid obstacle to drift with viscosity.

Two-Relaxation-Time (TRT) fixes that in four extra lines. Split every opposite pair `(f[i], f[OPP[i]])` into its symmetric (even) and antisymmetric (odd) parts:
- The even part relaxes at `omega_plus = 1 / tau_plus`, which controls fluid viscosity.
- The odd part relaxes at `omega_minus = 1 / tau_minus`, chosen so `(tau_plus - 0.5) * (tau_minus - 0.5) = 3 / 16`. That magic parameter locks bounce-back walls exactly halfway between fluid and solid cells at every viscosity.

There is one more practical detail every real wind tunnel needs: a fixed-pressure outlet reflects arriving vortices back upstream as acoustic waves. Ramping the viscosity smoothly over the final `2.5` body diameters toward a low Reynolds number (`4.0`) wears vortices down quietly before they touch the exit:

```python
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
    tau_minus = 0.5 + (3.0 / 16.0) / (tau_plus - 0.5)
    return 1.0 / tau_plus, 1.0 / tau_minus
```

## Step 3: Streaming and Testing Mass Conservation

Streaming shifts each population layer one cell along `(CY[i], CX[i])` using `np.roll`. Before adding any walls or boundaries, test the core collision + streaming loop on a periodic box with random density and velocity perturbations:

```python
def verify_periodic_mass_conservation(nx: int = 32, ny: int = 24, steps: int = 50) -> float:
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
```

After 50 steps, relative total mass drift stays at `4.15e-15` (IEEE 754 float64 machine precision).

## Step 4: Obstacles (Bounce-Back) and Wind Boundaries (Zou-He)

To put a solid object in the flow, build a boolean mask `solid[y, x]`. For every link from a fluid cell pointing into a solid neighbor, **halfway bounce-back** simply reflects the post-collision population back along its opposite direction `OPP[i]`.

To drive wind through the tunnel, fix velocity `(u_in, 0)` on the left column (`x = 0`) and fix pressure (`rho = 1.0`, `uy = 0`) on the right column (`x = nx - 1`). After streaming, three incoming populations are unknown at each end; the **Zou and He (1997)** non-equilibrium bounce-back equations solve for all three in closed form:

```python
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
```

Top and bottom stay periodic automatically via `np.roll`.

## Step 5: Measuring Drag Directly via Momentum Exchange

One of the cleanest features of LBM is force measurement. Whenever a population `pop` travelling with velocity `c_i` hits a solid wall and bounces back with velocity `-c_i`, the momentum handed to the body on that link is `2 * c_i * pop`. Summing across all fluid-to-solid boundary links gives the exact total drag force `fx` and lift force `fy`:

```python
fx = 0.0
fy = 0.0
for i, ys, xs in boundary_links:
    opp = int(OPP[i])
    pop = f_post[i, ys, xs]
    f_next[opp, ys, xs] = pop
    total_pop = float(np.sum(pop))
    fx += 2.0 * float(CX[i]) * total_pop
    fy += 2.0 * float(CY[i]) * total_pop
```

Dividing by dynamic pressure times reference diameter `D` turns force into the dimensionless drag coefficient:

```text
C_d = fx / (0.5 * rho_0 * u_in^2 * D)
```

Notice that `D` stays fixed to the cargo cylinder diameter even when you add a fairing around it, so making a body taller or thicker cannot artificially lower `C_d`.

## Step 6: Running the Wind Tunnel and Checking Sub-Cell Sensitivity

Now compare two geometries at `Re = 100` (`150 x 80` grid, cylinder diameter `D = 10` cells, `u_in = 0.06`, `1800` steps):
1. A bare circular cargo cylinder (`cylinder_mask`).
2. The same cylinder wrapped inside a teardrop fairing of identical frontal height (`fairing_mask`).
3. The exact same teardrop fairing shifted by `(+0.5, +0.5)` grid cells to see how much coarse staircase rasterization moves the score.

Run the standalone script:

```bash
python examples/lbm_from_scratch.py --ppm wake.ppm
```

Verified output:

```text
Periodic mass conservation error (50 steps): 4.15e-15
Bare cylinder drag (C_d):                    1.4793
Streamlined fairing drag (C_d):              1.3089 (-11.5%)
Same fairing shifted (+0.5, +0.5) cells:     1.3015 (staircase spread 0.6%)
```

A bare cylinder at `Re = 100` in a periodic tunnel of height `8 D` lands right around `1.48` (matching the finer curved-wall solver's `1.5089` within 2%). Adding a tapered tail closes the low-pressure wake behind the cylinder and drops drag by `11.5%`, while shifting the identical shape by half a cell already moves the staircase reading slightly (`0.6%` here, and up to `10%` on thinner polygon tails).

## Step 7: Saving a Wake Image with Zero Plotting Libraries

You do not need Matplotlib or Pillow to inspect the velocity field. The binary PPM (`P6`) format is a three-line ASCII header followed by raw RGB bytes:

```python
def write_ppm(path: Path, speed: np.ndarray, solid: np.ndarray, u_ref: float) -> None:
    ny, nx = speed.shape
    norm = np.clip(speed / (1.5 * u_ref), 0.0, 1.0)
    rgb = np.empty((ny, nx, 3), dtype=np.uint8)
    rgb[..., 0] = (255.0 * np.clip(1.6 * norm - 0.3, 0.0, 1.0)).astype(np.uint8)
    rgb[..., 1] = (255.0 * np.clip(1.5 * (1.0 - np.abs(norm - 0.55)), 0.0, 1.0)).astype(np.uint8)
    rgb[..., 2] = (255.0 * np.clip(1.4 * (1.0 - norm), 0.15, 1.0)).astype(np.uint8)
    rgb[solid] = np.array([24, 24, 28], dtype=np.uint8)
    header = f"P6\n{nx} {ny}\n255\n".encode("ascii")
    path.write_bytes(header + rgb[::-1].tobytes())
```

## Where to Go Next

Once this 200-line Python tunnel makes sense, the rest of this repository builds three upgrades on top of the exact same physics:
- **Curved walls (`src/tunnel_taught/tunnel.py`):** Replaces staircase bounce-back with Bouzidi sub-cell link interpolation (`q` in `(0, 1]`) and averages four sub-cell grid offsets so sharp tails cannot exploit grid alignment.
- **Interactive WebGPU version (`web/`):** Runs the same D2Q9 TRT kernel in WGSL shaders directly in the browser at [zuhalsicimkaradavut.com/tunnel-taught](https://zuhalsicimkaradavut.com/tunnel-taught/).
- **Full mathematical notes:** See [`docs/how-the-tunnel-works.md`](how-the-tunnel-works.md) for the channel validation bands, sound-wave behavior, and design trade-offs.
