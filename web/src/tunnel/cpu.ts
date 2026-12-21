// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// 2D lattice Boltzmann tunnel in plain numbers (D2Q9, two relaxation times, halfway bounce-back,
// Zou-He inlet and outlet, periodic top and bottom). Same settings and same order of steps as the
// practice judge in Python, so a shape gets the same drag here.
import { latticeOf, rasterise, wallLinks } from "./lattice.ts";
import { blendAfter, edgeRows, pressureCoefficient, sampleFlow, type FlowSample } from "./probe.ts";
import { scoreRun } from "./score.ts";
import type { Health, Outline, Score, Tunnel, TunnelConfig } from "./types.ts";

export interface CpuTunnel extends Tunnel {
  /** Grid size in cells, along the wind and across it. */
  readonly nx: number;
  readonly ny: number;
  /** 1 where a cell is solid. Cell (i, j) sits at index i * ny + j. */
  readonly solid: Uint8Array;
  /** One lattice step. False once the numbers have blown up. */
  step(): boolean;
  /** Writes the velocity of every cell, indexed like `solid`. */
  velocity(ux: Float64Array, uy: Float64Array): void;
  /** Total mass of the fluid cells. */
  mass(): number;
  /**
   * The pressure coefficient of every cell, indexed like `solid`, 0 inside the body: the averaged density
   * against the tunnel's edge rows at that distance downwind (see probe.ts).
   */
  pressure(cp: Float64Array): void;
  /** The flow at cell (i, j), i along the wind from the inlet, j up from the bottom. */
  sample(i: number, j: number): FlowSample;
}

// Lattice weights: the resting population, the four axis directions, the four diagonals.
const W0 = 4 / 9, W1 = 1 / 9, W5 = 1 / 36;

// Milliseconds of solver work per animation frame. Once the measurement is over the flow only
// has to keep moving on screen, so it gets less.
const FRAME_BUDGET_MEASURING = 13, FRAME_BUDGET_IDLE = 4;

export function makeCpuTunnel(config: TunnelConfig): CpuTunnel {
  const { nx, ny, omegaEven: ratesEven, omegaOdd: ratesOdd, forceToCoefficient } = latticeOf(config);
  const cells = nx * ny, U = config.u;
  const steps = Math.floor(config.flowThroughs * nx / U);

  // Populations by direction: 0 rest, 1 east, 2 north, 3 west, 4 south, 5 NE, 6 NW, 7 SW, 8 SE.
  // f holds the state, g the state after collision. One array per direction keeps the inner loops fast.
  const field = () => new Float64Array(cells);
  const f0 = field(), f1 = field(), f2 = field(), f3 = field(), f4 = field(), f5 = field(), f6 = field(), f7 = field(), f8 = field();
  const g0 = field(), g1 = field(), g2 = field(), g3 = field(), g4 = field(), g5 = field(), g6 = field(), g7 = field(), g8 = field();
  const solid = new Uint8Array(cells);
  // Per cell, the links that end at a wall, one bit per direction (see `wallLinks`).
  const walls = new Uint16Array(cells);
  const EAST = 1 << 1, NORTH = 1 << 2, WEST = 1 << 3, SOUTH = 1 << 4, NE = 1 << 5, NW = 1 << 6, SW = 1 << 7, SE = 1 << 8;
  const drag = new Float64Array(steps), lift = new Float64Array(steps), pressureDrag = new Float64Array(steps);
  // The density averaged over about one shedding period, for the pressure picture and the probe.
  const meanDensity = new Float64Array(cells);
  const edge = edgeRows(config);
  let t = 0, blownUp = false;

  function setShape(outline: Outline | null): void {
    rasterise(config, outline, solid, (i, j) => i * ny + j);
    wallLinks(config, outline, solid, walls, (i, j) => i * ny + j);
    reset();
  }

  // Uniform wind with a slight sideways ripple, so that vortex shedding starts without waiting for round-off.
  function reset(): void {
    t = 0;
    meanDensity.fill(1);
    blownUp = false;
    for (let i = 0; i < nx; i++) {
      const uy = 0.01 * U * Math.sin(4 * Math.PI * (i + 0.5) / nx);
      const base = 1 - 1.5 * (U * U + uy * uy);
      const equilibrium = (cx: number, cy: number, w: number) => {
        const cu = 3 * (cx * U + cy * uy);
        return w * (base + cu + 0.5 * cu * cu);
      };
      const e0 = equilibrium(0, 0, W0);
      const e1 = equilibrium(1, 0, W1), e2 = equilibrium(0, 1, W1), e3 = equilibrium(-1, 0, W1), e4 = equilibrium(0, -1, W1);
      const e5 = equilibrium(1, 1, W5), e6 = equilibrium(-1, 1, W5), e7 = equilibrium(-1, -1, W5), e8 = equilibrium(1, -1, W5);
      for (let j = 0; j < ny; j++) {
        const k = i * ny + j;
        f0[k] = g0[k] = e0;
        f1[k] = g1[k] = e1; f2[k] = g2[k] = e2; f3[k] = g3[k] = e3; f4[k] = g4[k] = e4;
        f5[k] = g5[k] = e5; f6[k] = g6[k] = e6; f7[k] = g7[k] = e7; f8[k] = g8[k] = e8;
      }
    }
  }

  function step(): boolean {
    // Collide. The even and odd parts of each opposite pair relax at different rates.
    for (let k = 0; k < cells; k++) {
      if (solid[k]) continue;
      const column = (k / ny) | 0, omegaEven = ratesEven[column], omegaOdd = ratesOdd[column];
      const a0 = f0[k], a1 = f1[k], a2 = f2[k], a3 = f3[k], a4 = f4[k], a5 = f5[k], a6 = f6[k], a7 = f7[k], a8 = f8[k];
      const rho = a0 + a1 + a2 + a3 + a4 + a5 + a6 + a7 + a8;
      const ux = (a1 - a3 + a5 - a6 - a7 + a8) / rho, uy = (a2 - a4 + a5 + a6 - a7 - a8) / rho;
      const usq = 1.5 * (ux * ux + uy * uy);
      g0[k] = a0 - omegaEven * (a0 - W0 * rho * (1 - usq));
      let cu = 3 * ux, even = W1 * rho * (1 + 0.5 * cu * cu - usq), odd = W1 * rho * cu;
      let dEven = omegaEven * (0.5 * (a1 + a3) - even), dOdd = omegaOdd * (0.5 * (a1 - a3) - odd);
      g1[k] = a1 - dEven - dOdd; g3[k] = a3 - dEven + dOdd;
      cu = 3 * uy; even = W1 * rho * (1 + 0.5 * cu * cu - usq); odd = W1 * rho * cu;
      dEven = omegaEven * (0.5 * (a2 + a4) - even); dOdd = omegaOdd * (0.5 * (a2 - a4) - odd);
      g2[k] = a2 - dEven - dOdd; g4[k] = a4 - dEven + dOdd;
      cu = 3 * (ux + uy); even = W5 * rho * (1 + 0.5 * cu * cu - usq); odd = W5 * rho * cu;
      dEven = omegaEven * (0.5 * (a5 + a7) - even); dOdd = omegaOdd * (0.5 * (a5 - a7) - odd);
      g5[k] = a5 - dEven - dOdd; g7[k] = a7 - dEven + dOdd;
      cu = 3 * (uy - ux); even = W5 * rho * (1 + 0.5 * cu * cu - usq); odd = W5 * rho * cu;
      dEven = omegaEven * (0.5 * (a6 + a8) - even); dOdd = omegaOdd * (0.5 * (a6 - a8) - odd);
      g6[k] = a6 - dEven - dOdd; g8[k] = a8 - dEven + dOdd;
    }

    // Stream: every population is pulled from the cell it left. Where a wall ends the link to that
    // cell, the opposite population of this cell comes back instead, and twice its momentum goes to the body.
    // The isotropic equilibrium portion 2 * w_o * (rho - 1) * cx_o is the pressure (form) drag; the remainder
    // is viscous skin friction.
    let fx = 0, fy = 0, fxp = 0;
    const last = nx - 1;
    for (let i = 0; i < nx; i++) {
      const west = i > 0, east = i < last;
      for (let j = 0; j < ny; j++) {
        const k = i * ny + j;
        if (solid[k]) continue;
        const below = j === 0 ? ny - 1 : j - 1, above = j === ny - 1 ? 0 : j + 1;
        const wall = walls[k];
        const drho = wall !== 0
          ? g0[k] + g1[k] + g2[k] + g3[k] + g4[k] + g5[k] + g6[k] + g7[k] + g8[k] - 1
          : 0;
        let v: number;
        f0[k] = g0[k];
        if (wall & SOUTH) { v = g4[k]; f2[k] = v; fy -= 2 * v; } else f2[k] = g2[i * ny + below];
        if (wall & NORTH) { v = g2[k]; f4[k] = v; fy += 2 * v; } else f4[k] = g4[i * ny + above];
        if (west) {
          if (wall & WEST) { v = g3[k]; f1[k] = v; fx -= 2 * v; fxp -= 2 * W1 * drho; } else f1[k] = g1[k - ny];
          if (wall & SW) { v = g7[k]; f5[k] = v; fx -= 2 * v; fy -= 2 * v; fxp -= 2 * W5 * drho; } else f5[k] = g5[(i - 1) * ny + below];
          if (wall & NW) { v = g6[k]; f8[k] = v; fx -= 2 * v; fy += 2 * v; fxp -= 2 * W5 * drho; } else f8[k] = g8[(i - 1) * ny + above];
        } else { f1[k] = g1[k]; f5[k] = g5[k]; f8[k] = g8[k]; }   // placeholders: the inlet rule below sets them
        if (east) {
          if (wall & EAST) { v = g1[k]; f3[k] = v; fx += 2 * v; fxp += 2 * W1 * drho; } else f3[k] = g3[k + ny];
          if (wall & SE) { v = g8[k]; f6[k] = v; fx += 2 * v; fy -= 2 * v; fxp += 2 * W5 * drho; } else f6[k] = g6[(i + 1) * ny + below];
          if (wall & NE) { v = g5[k]; f7[k] = v; fx += 2 * v; fy += 2 * v; fxp += 2 * W5 * drho; } else f7[k] = g7[(i + 1) * ny + above];
        } else { f3[k] = g3[k]; f6[k] = g6[k]; f7[k] = g7[k]; }   // placeholders: the outlet rule below sets them
      }
    }

    // Inlet: fixed velocity. Outlet: fixed pressure (Zou and He).
    const outlet = last * ny;
    for (let j = 0; j < ny; j++) {
      const rho = (f0[j] + f2[j] + f4[j] + 2 * (f3[j] + f6[j] + f7[j])) / (1 - U);
      f1[j] = f3[j] + (2 / 3) * rho * U;
      f5[j] = f7[j] - 0.5 * (f2[j] - f4[j]) + (1 / 6) * rho * U;
      f8[j] = f6[j] + 0.5 * (f2[j] - f4[j]) + (1 / 6) * rho * U;
      const k = outlet + j;
      const uOut = -1 + (f0[k] + f2[k] + f4[k] + 2 * (f1[k] + f5[k] + f8[k]));
      f3[k] = f1[k] - (2 / 3) * uOut;
      f7[k] = f5[k] + 0.5 * (f2[k] - f4[k]) - (1 / 6) * uOut;
      f6[k] = f8[k] - 0.5 * (f2[k] - f4[k]) - (1 / 6) * uOut;
    }

    const cdNow = fx * forceToCoefficient, clNow = fy * forceToCoefficient, cdpNow = fxp * forceToCoefficient;
    if (!Number.isFinite(cdNow) || !Number.isFinite(clNow) || !Number.isFinite(cdpNow)) {
      blownUp = true;
    } else if (t < steps) {
      drag[t] = cdNow;
      lift[t] = clNow;
      pressureDrag[t] = cdpNow;
    }
    t++;
    return !blownUp;
  }

  function advanceFrame(): void {
    const start = performance.now(), before = t;
    const budget = t < steps ? FRAME_BUDGET_MEASURING : FRAME_BUDGET_IDLE;
    while (performance.now() - start < budget) {
      if (!step()) break;
      if (t === steps) break;   // hand the finished measurement to the page at once
    }
    average(t - before);
  }

  function velocity(ux: Float64Array, uy: Float64Array): void {
    for (let k = 0; k < cells; k++) {
      if (solid[k]) { ux[k] = 0; uy[k] = 0; continue; }
      const rho = f0[k] + f1[k] + f2[k] + f3[k] + f4[k] + f5[k] + f6[k] + f7[k] + f8[k];
      ux[k] = (f1[k] - f3[k] + f5[k] - f6[k] - f7[k] + f8[k]) / rho;
      uy[k] = (f2[k] - f4[k] + f5[k] + f6[k] - f7[k] - f8[k]) / rho;
    }
  }

  function mass(): number {
    let sum = 0;
    for (let k = 0; k < cells; k++) {
      if (!solid[k]) sum += f0[k] + f1[k] + f2[k] + f3[k] + f4[k] + f5[k] + f6[k] + f7[k] + f8[k];
    }
    return sum;
  }

  /** Folds the density of now into the running average, once a frame: `stepsSince` steps have run since the last time. */
  function average(stepsSince: number): void {
    if (stepsSince <= 0) return;
    const blend = blendAfter(stepsSince, config);
    for (let k = 0; k < cells; k++) {
      if (solid[k]) continue;
      const rho = f0[k] + f1[k] + f2[k] + f3[k] + f4[k] + f5[k] + f6[k] + f7[k] + f8[k];
      meanDensity[k] += blend * (rho - meanDensity[k]);
    }
  }

  /** The mean averaged density of the edge rows of column i (see probe.ts). */
  function edgeMean(i: number): number {
    let sum = 0;
    for (let e = 0; e < edge; e++) sum += meanDensity[i * ny + e] + meanDensity[i * ny + ny - 1 - e];
    return sum / (2 * edge);
  }

  function pressure(cp: Float64Array): void {
    for (let i = 0; i < nx; i++) {
      const reference = edgeMean(i);
      for (let j = 0; j < ny; j++) {
        const k = i * ny + j;
        cp[k] = solid[k] ? 0 : pressureCoefficient(meanDensity[k], reference, config);
      }
    }
  }

  const populations = [f0, f1, f2, f3, f4, f5, f6, f7, f8];
  // Held at the inlet and the outlet, wrapped at the top and the bottom, as the flow is.
  const cell = (i: number, j: number) => Math.max(0, Math.min(nx - 1, i)) * ny + ((j % ny) + ny) % ny;
  function sample(i: number, j: number): FlowSample {
    const k = cell(i, j);
    const cp = solid[k] ? 0 : pressureCoefficient(meanDensity[k], edgeMean(Math.floor(k / ny)), config);
    return sampleFlow((q, di, dj) => populations[q][cell(i + di, j + dj)], (di, dj) => solid[cell(i + di, j + dj)] === 1,
      false, cp, config);
  }

  const score = (): Score | null => scoreRun(drag, lift, Math.min(t, steps), steps, pressureDrag);
  const health = (): Health => (blownUp ? "unstable" : "ok");

  setShape(null);

  return {
    nx, ny, steps, stepsPerSample: 1, dragSamples: drag, solid,
    setShape, step, advanceFrame, velocity, mass, pressure, sample, score, health,
    time: () => t,
  };
}
