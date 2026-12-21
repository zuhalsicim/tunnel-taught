// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { Outline, TunnelConfig } from "./types.ts";

/** The Reynolds number the air has at the outlet, at the end of the damping stretch. No vortex survives it. */
const DAMPING_RE = 4;

/** What both back ends derive from the settings before the first step. */
export function latticeOf(config: TunnelConfig) {
  const { n, u } = config;
  const nx = config.length * n;
  const viscosity = u * n / config.re;
  // Over the last `dampingLength` before the outlet the viscosity rises with the square of the way into
  // that stretch. A vortex that reaches the outlet at full strength is turned into a sound wave by the
  // fixed pressure there, and the wave can grow between outlet and inlet; the thick air wears it down first.
  const dampingCells = config.dampingLength * n;
  const thicker = Math.max(config.re / DAMPING_RE, 1) - 1;
  const omegaEven = new Float64Array(nx), omegaOdd = new Float64Array(nx);
  for (let i = 0; i < nx; i++) {
    const wayIn = dampingCells > 0 ? Math.max((i + 0.5 - nx) / dampingCells + 1, 0) : 0;
    const tauEven = 3 * viscosity * (1 + thicker * wayIn * wayIn) + 0.5;
    // The product (tauEven - 0.5)(tauOdd - 0.5) = 3/16 puts a bounce-back wall exactly halfway
    // between two cells, whatever the viscosity.
    const tauOdd = 0.5 + (3 / 16) / (tauEven - 0.5);
    omegaEven[i] = 1 / tauEven;
    omegaOdd[i] = 1 / tauOdd;
  }
  return {
    nx,
    ny: config.height * n,
    /** The relaxation rates of the even and the odd parts, per column. */
    omegaEven,
    omegaOdd,
    dampingCells,
    /** How many times thicker than in the tunnel the air is at the outlet, less one. */
    thicker,
    /** Turns a force per step into a coefficient on the cargo diameter. */
    forceToCoefficient: 2 / (u * u * n),
  };
}

/**
 * Marks the cells whose centre lies in the cargo or inside the outline. The cargo is always solid.
 * The back ends store their grids in different orders, so each passes its own `cellIndex`.
 */
export function rasterise(
  config: TunnelConfig,
  outline: Outline | null,
  solid: Uint8Array | Uint32Array,
  cellIndex: (i: number, j: number) => number,
): void {
  const { n } = config;
  const nx = config.length * n, ny = config.height * n;
  const vertices = outline !== null && outline.length >= 3 ? outline : null;
  for (let i = 0; i < nx; i++) {
    const x = (i + 0.5) / n - config.centre;
    for (let j = 0; j < ny; j++) {
      const y = (j + 0.5) / n - 0.5 * config.height;
      const inCargo = x * x + y * y < 0.25;
      solid[cellIndex(i, j)] = inCargo || (vertices !== null && isInside(vertices, x, y)) ? 1 : 0;
    }
  }
}

/** The eight links of a cell as steps in cells: 1 east, 2 north, 3 west, 4 south, 5 to 8 the diagonals. */
const CX = [0, 1, 0, -1, 0, 1, -1, -1, 1], CY = [0, 0, 1, 0, -1, 1, 1, -1, -1];
const OPPOSITE = [0, 3, 4, 1, 2, 7, 8, 5, 6];
/** How far past its ends a link or an edge still counts as crossed, so that rounding opens no gap at a corner. */
const EDGE_SLACK = 1e-9;

/**
 * Writes, for every cell, the links that end at a wall: bit d is set when the link in direction d runs
 * into a solid cell, or crosses the outline on its way to a fluid one. The second case turns a part of
 * the body that is thinner than a cell into a thin plate; without it that part is a gap wherever no
 * cell centre happens to lie in it. Solid cells get 0. `solid` is the mask from `rasterise`.
 */
export function wallLinks(
  config: TunnelConfig,
  outline: Outline | null,
  solid: Uint8Array | Uint32Array,
  walls: Uint16Array,
  cellIndex: (i: number, j: number) => number,
): void {
  const { n } = config;
  const nx = config.length * n, ny = config.height * n;
  const vertices = outline !== null && outline.length >= 3 ? outline : null;
  // Only a link that starts within one cell of the outline's box can cross the outline.
  let xLow = Infinity, xHigh = -Infinity, yLow = Infinity, yHigh = -Infinity;
  for (const [x, y] of vertices ?? []) {
    xLow = Math.min(xLow, x - 1 / n); xHigh = Math.max(xHigh, x + 1 / n);
    yLow = Math.min(yLow, y - 1 / n); yHigh = Math.max(yHigh, y + 1 / n);
  }
  walls.fill(0);
  for (let i = 0; i < nx; i++) {
    const x = (i + 0.5) / n - config.centre;
    for (let j = 0; j < ny; j++) {
      const k = cellIndex(i, j);
      if (solid[k]) continue;
      const y = (j + 0.5) / n - 0.5 * config.height;
      const nearOutline = vertices !== null && x >= xLow && x <= xHigh && y >= yLow && y <= yHigh;
      for (let d = 1; d < 9; d++) {
        const ni = i + CX[d];
        if (ni < 0 || ni >= nx) continue;   // the inlet and the outlet have their own rules
        const neighbour = cellIndex(ni, (j + CY[d] + ny) % ny);
        if (solid[neighbour]) {
          walls[k] |= 1 << d;
        } else if (nearOutline && d < OPPOSITE[d] && crossesOutline(vertices, x, y, CX[d] / n, CY[d] / n)) {
          // Tested once per link, from one of its two cells, so it is cut for both or for neither.
          walls[k] |= 1 << d;
          walls[neighbour] |= 1 << OPPOSITE[d];
        }
      }
    }
  }
}

/**
 * Whether the link from (px, py) along (dx, dy) crosses an edge of the outline between its ends. A crossing
 * at an end is a cell centre that lies on the outline; it cuts nothing, or that cell would be walled in.
 */
function crossesOutline(outline: Outline, px: number, py: number, dx: number, dy: number): boolean {
  for (let a = 0; a < outline.length; a++) {
    const [x1, y1] = outline[a];
    const [x2, y2] = outline[(a + 1) % outline.length];
    const ex = x2 - x1, ey = y2 - y1, wx = x1 - px, wy = y1 - py;
    // Link p + t d against edge a + s e. A link parallel to the edge divides by zero and compares false.
    const den = dx * ey - dy * ex;
    const t = (wx * ey - wy * ex) / den, s = (wx * dy - wy * dx) / den;
    if (t > EDGE_SLACK && t < 1 - EDGE_SLACK && s >= -EDGE_SLACK && s <= 1 + EDGE_SLACK) return true;
  }
  return false;
}

/** Even-odd rule: inside when a ray to the right crosses the outline an odd number of times. */
export function isInside(outline: Outline, px: number, py: number): boolean {
  let inside = false;
  for (let a = 0; a < outline.length; a++) {
    const [x1, y1] = outline[a];
    const [x2, y2] = outline[(a + 1) % outline.length];
    if ((y1 > py) !== (y2 > py) && px < x1 + (py - y1) * (x2 - x1) / (y2 - y1)) inside = !inside;
  }
  return inside;
}
