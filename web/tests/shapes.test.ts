// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { clearance, holdsCargo, isSimple, mirrorPartners, round3 } from "../src/edit.ts";
import { AIRFOIL_RANGE, startShape, WRAP, type Airfoil, type StartKind } from "../src/shapes.ts";
import { TUNNEL } from "../src/tunnel/config.ts";
import type { Outline } from "../src/tunnel/types.ts";

const START: Airfoil = {
  thickness: AIRFOIL_RANGE.thickness.start,
  camber: AIRFOIL_RANGE.camber.start,
  camberAt: AIRFOIL_RANGE.camberAt.start,
};

function inBox(outline: Outline): boolean {
  return outline.every(([x, y]) => x >= TUNNEL.xMin && x <= TUNNEL.xMax && Math.abs(y) <= TUNNEL.yMax);
}

/** Everything a starting shape promises: it holds the cargo snugly, runs around once, fits and keeps thousandths. */
function expectValid(outline: Outline): void {
  expect(holdsCargo(outline)).toBe(true);
  expect(isSimple(outline)).toBe(true);
  expect(inBox(outline)).toBe(true);
  expect(outline.length).toBeLessThanOrEqual(TUNNEL.maxVertices);
  expect(clearance(outline)).toBeCloseTo(WRAP, 2);
  for (const [x, y] of outline) {
    expect(round3(x)).toBe(x);
    expect(round3(y)).toBe(y);
  }
}

describe("the starting shapes", () => {
  for (const kind of ["teardrop", "ellipse", "wedge", "airfoil"] as StartKind[]) {
    it(`wraps a ${kind} snugly around the cargo, inside the build box`, () => {
      expectValid(startShape(kind, START));
    });
  }

  it("are symmetric about the wind axis, so the mirror lock works on them", () => {
    for (const kind of ["teardrop", "ellipse", "wedge", "airfoil"] as StartKind[]) {
      expect(mirrorPartners(startShape(kind, START)), kind).not.toBeNull();
    }
  });

  it("put the teardrop's point and the wedge's back downwind, the wedge's point upwind", () => {
    const drop = startShape("teardrop", START), wedge = startShape("wedge", START);
    expect(Math.max(...drop.map(([x]) => x))).toBeGreaterThan(1.5);
    expect(Math.min(...wedge.map(([x]) => x))).toBeLessThan(-1.2);
    expect(Math.max(...wedge.map(([x]) => x))).toBeLessThan(0.7);
  });
});

describe("the airfoil family", () => {
  const { thickness, camber, camberAt } = AIRFOIL_RANGE;

  it("gives a valid shape at every corner and the middle of the sliders' ranges", () => {
    for (const t of [thickness.min, thickness.start, thickness.max]) {
      for (const m of [camber.min, camber.max]) {
        for (const p of [camberAt.min, camberAt.max]) expectValid(startShape("airfoil", { thickness: t, camber: m, camberAt: p }));
      }
    }
  });

  it("leaves the build box when it is thinner than the slider allows", () => {
    expect(inBox(startShape("airfoil", { ...START, thickness: thickness.min - 0.02 }))).toBe(false);
  });

  it("is longer the thinner it is, and lifts its middle with camber", () => {
    const length = (o: Outline) => Math.max(...o.map(([x]) => x)) - Math.min(...o.map(([x]) => x));
    expect(length(startShape("airfoil", { ...START, thickness: 0.2 }))).toBeGreaterThan(length(startShape("airfoil", START)));
    const cambered = startShape("airfoil", { ...START, camber: 0.06 });
    expect(mirrorPartners(cambered)).toBeNull();
    // The tail of a cambered section sits below the cargo centre, its nose too: the middle is lifted.
    expect(cambered[0][1]).toBeLessThan(0);
  });
});
