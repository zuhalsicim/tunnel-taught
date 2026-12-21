// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import fc from "fast-check";
import { describe, expect, it } from "vitest";
import { cargoOutline, holdsCargo, round3 } from "../src/edit.ts";
import { outwardNormals, PUSH, sensitivity, shade } from "../src/hint.ts";
import { CLEARANCE_RADIUS, GRID_MIN_PIXELS, gridStep, snapPoint } from "../src/snap.ts";
import { TUNNEL } from "../src/tunnel/config.ts";
import { makeCpuTunnel } from "../src/tunnel/cpu.ts";
import { averagingSteps, blendAfter, cellAt, pressureCoefficient, sampleFlow } from "../src/tunnel/probe.ts";
import type { Outline, Point } from "../src/tunnel/types.ts";

fc.configureGlobal({ numRuns: 200, seed: 2026 });

describe("snapping", () => {
  it("picks the finest grid whose lines lie far enough apart on the screen", () => {
    expect(gridStep(48)).toBe(0.5);
    expect(gridStep(160)).toBe(0.1);
    expect(gridStep(400)).toBe(0.05);
    expect(gridStep(5)).toBe(1);
    fc.assert(fc.property(fc.double({ min: 16, max: 2000, noNaN: true }), ppd => {
      expect(gridStep(ppd) * ppd).toBeGreaterThanOrEqual(GRID_MIN_PIXELS);
    }));
  });

  it("puts a point near a grid line on it, each coordinate on its own", () => {
    expect(snapPoint([1.03, 0.77], 0.1, 0.04)).toEqual({ point: [1, 0.8], x: 1, y: 0.8, circle: false });
    expect(snapPoint([1.05, 0.77], 0.1, 0.04)).toEqual({ point: [1.05, 0.8], x: null, y: 0.8, circle: false });
  });

  it("puts a point near the clearance circle on it, along the line from the cargo centre", () => {
    const { point, circle } = snapPoint([0, 0.57], 0.5, 0.03);
    expect(circle).toBe(true);
    expect(point).toEqual([0, CLEARANCE_RADIUS]);
    const slanted = snapPoint([0.39, 0.41], 0.5, 0.03);
    expect(Math.hypot(...slanted.point)).toBeCloseTo(CLEARANCE_RADIUS, 3);
    expect(slanted.point[1] / slanted.point[0]).toBeCloseTo(0.41 / 0.39, 2);
  });

  it("leaves a point alone that is near nothing, and always lands on thousandths", () => {
    expect(snapPoint([1.234, 1.567], 0.5, 0.03).point).toEqual([1.234, 1.567]);
    fc.assert(fc.property(fc.integer({ min: -3000, max: 9000 }), fc.integer({ min: -2000, max: 2000 }), (x, y) => {
      const [sx, sy] = snapPoint([x / 1000, y / 1000], 0.1, 0.03).point;
      expect(round3(sx)).toBe(sx);
      expect(round3(sy)).toBe(sy);
    }));
  });

  it("keeps the starting ring clear of the cargo when its corners snap to the circle", () => {
    const ring = cargoOutline(16).map(p => snapPoint(p, 0.5, 0.1).point);
    expect(holdsCargo(ring)).toBe(true);
  });
});

describe("where to push", () => {
  const square: Point[] = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
  const area = (outline: Outline) => {
    let sum = 0;
    outline.forEach(([x1, y1], a) => {
      const [x2, y2] = outline[(a + 1) % outline.length];
      sum += x1 * y2 - x2 * y1;
    });
    return Math.abs(sum) / 2;
  };

  it("points every corner out of the shape, whichever way its corners run", () => {
    expect(outwardNormals(square)[2]![0]).toBeCloseTo(Math.SQRT1_2);
    expect(outwardNormals(square)[2]![1]).toBeCloseTo(Math.SQRT1_2);
    const reversed = [...square].reverse();
    expect(outwardNormals(reversed)[1]![0]).toBeCloseTo(Math.SQRT1_2);
    expect(outwardNormals(reversed)[1]![1]).toBeCloseTo(Math.SQRT1_2);
  });

  it("measures the change per diameter pushed out, here of the area", () => {
    // Pushing a corner of a square out along the diagonal grows the area by half the diagonal per unit.
    expect(sensitivity(square, 2, null, area, TUNNEL)!.slope).toBeCloseTo(Math.SQRT2, 1);
    expect(sensitivity(square, 2, null, outline => -area(outline), TUNNEL)!.slope).toBeCloseTo(-Math.SQRT2, 1);
    expect(sensitivity(square, 2, null, area, TUNNEL)).toMatchObject({ out: true, in: true });
  });

  it("moves the mirror partner too when the lock is on, as a drag would", () => {
    const ring = cargoOutline(16);
    const alone = sensitivity(ring, 3, null, area, TUNNEL)!, paired = sensitivity(ring, 3, [0, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1], area, TUNNEL)!;
    expect(paired.slope).toBeCloseTo(2 * alone.slope, 1);
  });

  it("pushes one way only when the other would cut into the cargo", () => {
    const ring = cargoOutline(16);
    const seen: Outline[] = [];
    const value = sensitivity(ring, 4, null, outline => {
      seen.push(outline);
      return area(outline);
    }, TUNNEL);
    expect(value!.slope).toBeGreaterThan(0);
    // Inwards is closed, so the hint never points that way.
    expect(value).toMatchObject({ out: true, in: false });
    // The shape itself and the one pushed out: the inward push would cut the cargo and is never guessed.
    expect(seen).toHaveLength(2);
    expect(seen.every(holdsCargo)).toBe(true);
    expect(seen.some(outline => outline === ring)).toBe(true);
    expect(PUSH).toBeGreaterThan(1 / 16);
  });

  it("never points out of the build box, where the panel would hold the point", () => {
    const { xMax } = TUNNEL;
    const atEdge: Point[] = [[xMax - 2, -1], [xMax, -1], [xMax, 1], [xMax - 2, 1]];
    expect(sensitivity(atEdge, 2, null, area, TUNNEL)).toMatchObject({ out: false, in: true });
  });

  it("has nothing to say about a corner with no outward direction", () => {
    // Its two neighbours lie on top of each other.
    expect(sensitivity([[0, 0], [1, 0], [2, 1], [1, 0]], 2, null, area, TUNNEL)).toBeNull();
  });

  it("shades from a plain handle to deep blue", () => {
    expect(shade(0)).toBe("rgb(243, 240, 232)");
    expect(shade(1)).toBe("rgb(31, 78, 156)");
    expect(shade(2)).toBe(shade(1));
  });
});

describe("the probe", () => {
  it("finds the cell a point lies in", () => {
    expect(cellAt(TUNNEL, [0, 0])).toEqual({ i: TUNNEL.centre * TUNNEL.n, j: TUNNEL.height * TUNNEL.n / 2 });
    expect(cellAt(TUNNEL, [-99, 99])).toEqual({ i: 0, j: TUNNEL.height * TUNNEL.n - 1 });
  });

  it("reads the wind ahead of the cargo at the start: wind speed, no swirl, no pressure yet", () => {
    const tunnel = makeCpuTunnel(TUNNEL);
    const { i, j } = cellAt(TUNNEL, [-3, 2]);
    const flow = tunnel.sample(i, j);
    expect(flow.solid).toBe(false);
    expect(flow.speed).toBeCloseTo(1, 2);
    expect(Math.abs(flow.swirl)).toBeLessThan(0.05);
    expect(Math.abs(flow.pressure)).toBeLessThan(0.01);
    const centre = cellAt(TUNNEL, [0, 0]);
    expect(tunnel.sample(centre.i, centre.j).solid).toBe(true);
  });

  it("agrees with the picture's own numbers, and reads the pressure the body makes, not the sound", () => {
    const tunnel = makeCpuTunnel(TUNNEL);
    // Two shedding periods, frame by frame as the page runs it: the average is folded in once a frame.
    while (tunnel.time() < 2 * averagingSteps(TUNNEL)) tunnel.advanceFrame();
    const cells = tunnel.nx * tunnel.ny;
    const ux = new Float64Array(cells), uy = new Float64Array(cells), cp = new Float64Array(cells);
    tunnel.velocity(ux, uy);
    tunnel.pressure(cp);
    const read = (point: [number, number]) => {
      const { i, j } = cellAt(TUNNEL, point);
      return { k: i * tunnel.ny + j, flow: tunnel.sample(i, j) };
    };
    const { k, flow } = read([1.5, 0.6]);
    expect(flow.speed).toBeCloseTo(Math.hypot(ux[k], uy[k]) / TUNNEL.u, 9);
    expect(flow.pressure).toBeCloseTo(cp[k], 9);
    // The nose meets the wind head on; the sides speed it up; far away the air is left alone.
    expect(read([-0.55, 0]).flow.pressure).toBeGreaterThan(0.8);
    expect(read([0, 0.6]).flow.pressure).toBeLessThan(-0.4);
    // Beside the body, two diameters off: no lobe that the reference itself would have put there.
    expect(Math.abs(read([0.5, 2.5]).flow.pressure)).toBeLessThan(0.2);
    expect(Math.abs(read([-3, 3]).flow.pressure)).toBeLessThan(0.2);
    expect(Math.abs(read([6, -3]).flow.pressure)).toBeLessThan(0.2);
  });

  it("averages over about one shedding period, however the steps fall into frames", () => {
    expect(blendAfter(averagingSteps(TUNNEL), TUNNEL)).toBeCloseTo(1 - 1 / Math.E, 12);
    fc.assert(fc.property(fc.integer({ min: 1, max: 5000 }), fc.integer({ min: 1, max: 5000 }), (a, b) => {
      // What survives of the old average after a then b steps is what survives after a + b at once.
      expect((1 - blendAfter(a, TUNNEL)) * (1 - blendAfter(b, TUNNEL))).toBeCloseTo(1 - blendAfter(a + b, TUNNEL), 12);
    }));
    expect(pressureCoefficient(1.001, 1, TUNNEL)).toBeCloseTo(0.001 / 3 / (0.5 * TUNNEL.u ** 2), 12);
  });

  it("reads the same flow from populations kept as their excess, as the graphics card keeps them", () => {
    const WEIGHTS = [4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36];
    // Populations of a made-up neighbourhood, full and as excess over the weights.
    const full = (q: number, di: number, dj: number) => WEIGHTS[q] * (1 + 0.01 * (q + 2 * di - dj)) + 0.001 * q * di;
    const plain = sampleFlow(full, () => false, false, 0.25, TUNNEL);
    const excess = sampleFlow((q, di, dj) => full(q, di, dj) - WEIGHTS[q], () => false, true, 0.25, TUNNEL);
    expect(excess.speed).toBeCloseTo(plain.speed, 12);
    expect(excess.swirl).toBeCloseTo(plain.swirl, 12);
    expect(excess.pressure).toBe(0.25);
  });
});
