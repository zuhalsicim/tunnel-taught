// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import fc from "fast-check";
import { describe, expect, it } from "vitest";
import { TUNNEL } from "../src/tunnel/config.ts";
import { latticeOf, rasterise, wallLinks } from "../src/tunnel/lattice.ts";
import type { Outline, Point } from "../src/tunnel/types.ts";

// A pull request is checked with the same outlines every time, so a red check comes from the change
// under review. The weekly run sets VITE_FUZZ_RUNS and draws new ones.
const weeklyRuns = Number(import.meta.env.VITE_FUZZ_RUNS ?? 0);
fc.configureGlobal(weeklyRuns > 0 ? { numRuns: weeklyRuns } : { numRuns: 100, seed: 2026 });

const { nx, ny } = latticeOf(TUNNEL);
const FORGOTTEN = 7;

function mask(outline: Outline | null): Uint8Array {
  const solid = new Uint8Array(nx * ny).fill(FORGOTTEN);
  rasterise(TUNNEL, outline, solid, (i, j) => i * ny + j);
  return solid;
}

const cargo = mask(null);
const inBox: fc.Arbitrary<Point> = fc.tuple(
  fc.double({ min: TUNNEL.xMin, max: TUNNEL.xMax, noNaN: true }),
  fc.double({ min: -TUNNEL.yMax, max: TUNNEL.yMax, noNaN: true }),
);
// Any two doubles: NaN, the infinities and numbers far outside the tunnel are among them.
const anywhere: fc.Arbitrary<Point> = fc.tuple(fc.double(), fc.double());

/** Corners on an ellipse, in order: a convex outline whose inside can be worked out a second way. */
const convex: fc.Arbitrary<Point[]> = fc.record({
  degrees: fc.uniqueArray(fc.integer({ min: 0, max: 359 }), { minLength: 3, maxLength: 12 }),
  cx: fc.double({ min: -1, max: 6, noNaN: true }),
  cy: fc.double({ min: -0.8, max: 0.8, noNaN: true }),
  a: fc.double({ min: 0.2, max: 2, noNaN: true }),
  b: fc.double({ min: 0.2, max: 1, noNaN: true }),
}).map(({ degrees, cx, cy, a, b }) => degrees.sort((p, q) => p - q).map((degree): Point => {
  const angle = degree * Math.PI / 180;
  return [cx + a * Math.cos(angle), cy + b * Math.sin(angle)];
}));

describe("the solid mask", () => {
  it("marks every cell and keeps the cargo, whatever is passed as an outline", () => {
    fc.assert(fc.property(fc.array(fc.oneof(anywhere, inBox), { maxLength: 80 }), (outline) => {
      const solid = mask(outline);
      for (let c = 0; c < solid.length; c++) {
        if (solid[c] > 1 || solid[c] < cargo[c]) return false;
      }
      return true;
    }));
  });

  it("does not depend on the corner an outline starts at", () => {
    fc.assert(fc.property(fc.array(inBox, { minLength: 3, maxLength: 64 }), fc.nat(), (outline, start) => {
      const k = start % outline.length;
      expect(mask([...outline.slice(k), ...outline.slice(0, k)])).toEqual(mask(outline));
    }));
  });

  it("puts a cell in a convex outline exactly when its centre is left of every edge", () => {
    fc.assert(fc.property(convex, (outline) => {
      const solid = mask(outline);
      for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
        const x = (i + 0.5) / TUNNEL.n - TUNNEL.centre, y = (j + 0.5) / TUNNEL.n - 0.5 * TUNNEL.height;
        let nearest = Infinity, leftOfAll = true;
        for (let a = 0; a < outline.length; a++) {
          const [x1, y1] = outline[a], [x2, y2] = outline[(a + 1) % outline.length];
          const distance = ((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) / Math.hypot(x2 - x1, y2 - y1);
          nearest = Math.min(nearest, Math.abs(distance));
          leftOfAll &&= distance > 0;
        }
        // A centre on an edge may fall either way.
        if (nearest > 1e-9 && (solid[i * ny + j] === 1) !== (leftOfAll || cargo[i * ny + j] === 1)) return false;
      }
      return true;
    }));
  });
});

const CX = [0, 1, 0, -1, 0, 1, -1, -1, 1], CY = [0, 0, 1, 0, -1, 1, 1, -1, -1];
const OPPOSITE = [0, 3, 4, 1, 2, 7, 8, 5, 6];

function links(outline: Outline | null): { solid: Uint8Array; walls: Uint16Array } {
  const solid = mask(outline), walls = new Uint16Array(nx * ny).fill(FORGOTTEN);
  wallLinks(TUNNEL, outline, solid, walls, (i, j) => i * ny + j);
  return { solid, walls };
}

describe("the links that end at a wall", () => {
  it("are the links into a solid cell, for the bare cargo", () => {
    const { solid, walls } = links(null);
    for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
      for (let d = 1; d < 9; d++) {
        const ni = i + CX[d], inside = ni >= 0 && ni < nx;
        const intoBody = !solid[i * ny + j] && inside && solid[ni * ny + (j + CY[d] + ny) % ny] === 1;
        expect((walls[i * ny + j] >> d & 1) === 1).toBe(intoBody);
      }
    }
  });

  it("close a tail that is thinner than a cell", () => {
    // A needle behind the cargo, 0.02 thick at its root: no cell fits into it.
    const { solid, walls } = links([[0.6, 0.01], [3, 0], [0.6, -0.01]]);
    const below = 0.5 * ny - 1, above = 0.5 * ny;   // the two rows next to the centreline
    for (let i = 0; i < nx; i++) {
      const x = (i + 0.5) / TUNNEL.n - TUNNEL.centre;
      if (x < 0.65 || x > 2.95) continue;
      expect(solid[i * ny + below] + solid[i * ny + above]).toBe(0);
      expect(walls[i * ny + below] >> 2 & 1).toBe(1);   // the link north
      expect(walls[i * ny + above] >> 4 & 1).toBe(1);   // the link south
    }
  });

  it("are cut for both cells of a link or for neither, and never start in a solid cell", () => {
    fc.assert(fc.property(fc.array(inBox, { minLength: 3, maxLength: 64 }), (outline) => {
      const { solid, walls } = links(outline);
      for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
        const k = i * ny + j;
        if (solid[k]) { if (walls[k] !== 0) return false; continue; }
        for (let d = 1; d < 9; d++) {
          const ni = i + CX[d];
          if (ni < 0 || ni >= nx) { if (walls[k] >> d & 1) return false; continue; }
          const neighbour = ni * ny + (j + CY[d] + ny) % ny;
          if (solid[neighbour]) { if (!(walls[k] >> d & 1)) return false; continue; }
          if ((walls[k] >> d & 1) !== (walls[neighbour] >> OPPOSITE[d] & 1)) return false;
        }
      }
      return true;
    }));
  });
});
