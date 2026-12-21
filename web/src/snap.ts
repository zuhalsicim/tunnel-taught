// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Snapping for a dragged corner while Ctrl (Cmd on a Mac) is held: to the lines of a grid and to a circle
// just outside the cargo. Distances on the screen decide what is close, so it feels the same at every size.
import { CARGO_RADIUS, round3 } from "./edit.ts";
import type { Point } from "./tunnel/types.ts";

/**
 * The circle a corner snaps to: a tenth of the cargo's radius outside it. Two corners on it less than 0.45
 * diameters apart keep the edge between them clear of the cargo.
 */
export const CLEARANCE_RADIUS = 1.1 * CARGO_RADIUS;

/** Grid spacings on offer, in cargo diameters. Each is a whole number of thousandths. */
const GRID_STEPS = [0.05, 0.1, 0.25, 0.5, 1];
/** Grid lines closer than this on the screen, in CSS pixels, are too dense to aim at. */
export const GRID_MIN_PIXELS = 16;
/** How close to a line or the circle, in CSS pixels, a corner has to come to snap to it. */
export const SNAP_PIXELS = 6;

/** The finest grid whose lines lie at least GRID_MIN_PIXELS apart at this many CSS pixels per diameter. */
export function gridStep(pixelsPerDiameter: number): number {
  return GRID_STEPS.find(step => step * pixelsPerDiameter >= GRID_MIN_PIXELS) ?? GRID_STEPS[GRID_STEPS.length - 1];
}

/** Where a snapped point went, and what it snapped to: a grid line in x, one in y, or the circle. */
export interface Snapped {
  point: Point;
  /** The x of the vertical grid line it snapped to, or null. */
  x: number | null;
  /** The y of the horizontal grid line it snapped to, or null. */
  y: number | null;
  circle: boolean;
}

/**
 * Snaps a point that comes within `reach` diameters of the clearance circle onto it, along the line from
 * the cargo centre; otherwise each coordinate within reach of a grid line onto that line. The circle wins
 * when both are near: it is the one place the grid does not offer.
 */
export function snapPoint([x, y]: Point, grid: number, reach: number): Snapped {
  const r = Math.hypot(x, y);
  if (r > 0 && Math.abs(r - CLEARANCE_RADIUS) <= reach) {
    const k = CLEARANCE_RADIUS / r;
    return { point: [round3(k * x) + 0, round3(k * y) + 0], x: null, y: null, circle: true };
  }
  const line = (value: number) => {
    const nearest = round3(Math.round(value / grid) * grid) + 0;
    return Math.abs(value - nearest) <= reach ? nearest : null;
  };
  const sx = line(x), sy = line(y);
  return { point: [sx ?? x, sy ?? y], x: sx, y: sy, circle: false };
}
