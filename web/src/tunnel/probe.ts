// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// The flow at one cell, as the probe reads it: speed, swirl and pressure, each in a unit that means
// something without the lattice. The same sums as the view shader and the processor's picture.
//
// Pressure is shown averaged, and against the edge of the tunnel at the same distance downwind. The impulsive
// start of a run sends sound waves up and down the tunnel; in the lattice they swing the pressure by as much
// as the body does, for the whole run. They run straight along the tunnel, the same at every height, so the
// rows at the top and the bottom of the tunnel carry them too, four diameters and more from any body; the
// average over about one shedding period wears down the rest. What is left is what the body does to the air,
// against the air beside it: the pressure coefficient a wind tunnel reports.
import type { TunnelConfig } from "./types.ts";

/** The three pictures of the flow the page can show. */
export type Field = "swirl" | "speed" | "pressure";

export interface FlowSample {
  /** True inside the body or the cargo: no flow to read. */
  solid: boolean;
  /** Speed in multiples of the wind speed. */
  speed: number;
  /** Vorticity in wind speeds per cargo diameter, positive counter-clockwise. */
  swirl: number;
  /**
   * Pressure coefficient: the pressure averaged over about one shedding period, less that of the tunnel's
   * edge rows at the same distance downwind, over the wind's dynamic pressure.
   */
  pressure: number;
}

/**
 * Lattice steps the pressure is averaged over: one shedding period of the bare cargo at a Strouhal number of
 * 0.16, n / (0.16 u). The vortices still show, as a slow sway; the sound waves, much faster, are averaged out.
 */
export function averagingSteps(config: TunnelConfig): number {
  return config.n / (0.16 * config.u);
}

/** The weight of the newest density in the running average, after `steps` lattice steps. */
export function blendAfter(steps: number, config: TunnelConfig): number {
  return 1 - Math.exp(-steps / averagingSteps(config));
}

/**
 * Rows at the top and at the bottom of the tunnel that set the reference pressure: one cargo diameter each.
 * The build box reaches two diameters from the axis and the tunnel five, so they lie three diameters and
 * more from any body; and they are the same rows, as the top and the bottom wrap into each other.
 */
export function edgeRows(config: TunnelConfig): number {
  return config.n;
}

/** The pressure coefficient of an averaged density against the averaged density of the edge rows there. */
export function pressureCoefficient(density: number, edgeMean: number, config: TunnelConfig): number {
  // The lattice's pressure is a third of its density.
  return (density - edgeMean) / 3 / (0.5 * config.u * config.u);
}

/**
 * Reads the flow at a cell from its 3 x 3 neighbourhood. `population(q, di, dj)` is population q of the
 * cell di, dj away, `solid(di, dj)` whether that cell is solid. `excess` is true when populations are kept
 * as their excess over the weights of still air of density 1, as the graphics card keeps them. `pressure`
 * is the cell's pressure coefficient, from the averaged densities.
 */
export function sampleFlow(
  population: (q: number, di: number, dj: number) => number,
  solid: (di: number, dj: number) => boolean,
  excess: boolean,
  pressure: number,
  config: TunnelConfig,
): FlowSample {
  const at = (di: number, dj: number) => {
    if (solid(di, dj)) return { ux: 0, uy: 0 };
    const f = (q: number) => population(q, di, dj);
    let sum = 0;
    for (let q = 0; q < 9; q++) sum += f(q);
    const rho = excess ? 1 + sum : sum;
    return {
      ux: (f(1) - f(3) + f(5) - f(6) - f(7) + f(8)) / rho,
      uy: (f(2) - f(4) + f(5) + f(6) - f(7) - f(8)) / rho,
    };
  };
  if (solid(0, 0)) return { solid: true, speed: 0, swirl: 0, pressure: 0 };
  const here = at(0, 0), U = config.u;
  // Central differences, a cell being 1 / n of a diameter.
  const curl = (at(1, 0).uy - at(-1, 0).uy - (at(0, 1).ux - at(0, -1).ux)) / 2;
  return {
    solid: false,
    speed: Math.hypot(here.ux, here.uy) / U,
    swirl: curl * config.n / U,
    pressure,
  };
}

/** The cell a point of the tunnel lies in, held inside the grid. */
export function cellAt(config: TunnelConfig, [x, y]: readonly [number, number]): { i: number; j: number } {
  const nx = config.length * config.n, ny = config.height * config.n;
  const i = Math.floor((x + config.centre) * config.n), j = Math.floor((y + config.height / 2) * config.n);
  return { i: Math.max(0, Math.min(nx - 1, i)), j: Math.max(0, Math.min(ny - 1, j)) };
}
