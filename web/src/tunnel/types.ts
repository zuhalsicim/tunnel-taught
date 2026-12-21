// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
/** A point in tunnel coordinates: cargo diameters, origin at the cargo centre, x downwind, y up. */
export type Point = readonly [x: number, y: number];

/** A closed outline. The last vertex joins the first. */
export type Outline = readonly Point[];

export interface TunnelConfig {
  /** Tunnel length in cargo diameters. */
  length: number;
  /** Tunnel height in cargo diameters. */
  height: number;
  /** Distance from the inlet to the cargo centre, in cargo diameters. */
  centre: number;
  /** Grid cells per cargo diameter. */
  n: number;
  /** Reynolds number on the cargo diameter. */
  re: number;
  /** Wind speed in cells per step. */
  u: number;
  /** Length of a measurement: how many times the wind crosses the tunnel. */
  flowThroughs: number;
  /** Length of the stretch before the outlet in which the air thickens, in cargo diameters. */
  dampingLength: number;
  /** The build box an outline has to stay inside: xMin to xMax, and yMax either side of the axis. */
  xMin: number;
  xMax: number;
  yMax: number;
  /** Number of vertices a drawn outline is resampled to. */
  maxVertices: number;
}

export interface Score {
  /** Drag coefficient on the cargo diameter. */
  drag: number;
  /** Pressure (form) drag component from isotropic density excess across wall links. */
  pressureDrag: number;
  /** Viscous skin-friction drag component (`drag - pressureDrag`). */
  frictionDrag: number;
  liftMean: number;
  /** Half the peak-to-peak swing of the lift: zero for a steady wake. */
  liftSwing: number;
  /** True once the whole measurement has been recorded. */
  done: boolean;
}

/** "unstable": the numbers have blown up for this shape. "lost": the graphics device is gone. */
export type Health = "ok" | "unstable" | "lost";

/** What the page needs from a tunnel, whichever back end computes the flow. */
export interface Tunnel {
  /** Lattice steps in one full measurement. */
  readonly steps: number;
  /** Lattice steps behind each entry of `dragSamples`. */
  readonly stepsPerSample: number;
  /** The drag coefficient over time, filled in as the run goes. */
  readonly dragSamples: Float64Array;
  /** Puts an outline (or only the cargo, for null) into the tunnel and restarts the flow. */
  setShape(outline: Outline | null): void;
  /** Does as much work as fits into one animation frame. */
  advanceFrame(): void;
  /** Lattice steps measured since the last restart. Reaches or passes `steps` when the measurement is complete. */
  time(): number;
  /** The score so far, or null while the measurement window has not opened. */
  score(): Score | null;
  health(): Health;
}
