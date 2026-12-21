// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { scoreRun } from "../src/tunnel/score.ts";

const TOTAL = 4000;
const samples = (value: (step: number) => number) => Float64Array.from({ length: TOTAL }, (_, step) => value(step));
const ramp = samples(step => step / 1000);
/** A lift that crosses its mean upwards at `phase`, `phase` + 100, ... */
const sine = (phase: number) => samples(step => 0.2 * Math.sin(2 * Math.PI * (step - phase) / 100));

describe("the score of a run", () => {
  it("is the mean over whole shedding periods, from the first upward crossing of the lift to the last", () => {
    // Crossings at 2050, 2150, ... 3950: the drag rises by 0.001 a step, so its mean between them is 3.
    const score = scoreRun(ramp, sine(50), TOTAL, TOTAL);
    expect(score?.drag).toBeCloseTo(3, 9);
    expect(score?.liftSwing).toBeCloseTo(0.2, 3);
    expect(score?.done).toBe(true);
  });

  it("does not jump when a crossing moves across a step", () => {
    // A window on whole steps would move the mean by 0.001 between these two runs.
    const before = scoreRun(ramp, sine(50 - 1e-7), TOTAL, TOTAL), after = scoreRun(ramp, sine(50 + 1e-7), TOTAL, TOTAL);
    expect(Math.abs(before!.drag - after!.drag)).toBeLessThan(1e-8);
  });

  it("is the mean over the whole second half when the wake is steady", () => {
    const score = scoreRun(ramp, samples(() => 0.3), TOTAL, TOTAL);
    expect(score?.drag).toBeCloseTo(0.5 * (2 + 3.999), 9);
    expect(score?.liftSwing).toBe(0);
  });

  it("reads no sample that has not been recorded yet", () => {
    // Three quarters of a run are recorded, and the slot after them holds what an unstable run left there.
    const recorded = 3000, drag = ramp.slice(), lift = samples(() => 0.3);
    drag[recorded] = lift[recorded] = NaN;
    const score = scoreRun(drag, lift, recorded, TOTAL);
    expect(score?.drag).toBeCloseTo(0.5 * (2 + 2.999), 9);
    expect(score?.liftMean).toBeCloseTo(0.3, 9);
  });

  it("waits until the second half has begun", () => {
    expect(scoreRun(ramp, sine(50), TOTAL / 2 + 1, TOTAL)).toBeNull();
    expect(scoreRun(ramp, sine(50), TOTAL / 2 + 2, TOTAL)?.done).toBe(false);
  });

  it("splits total drag cleanly into pressureDrag and frictionDrag over the same window", () => {
    const pressure = samples(step => 0.6 * (step / 1000));
    const score = scoreRun(ramp, sine(50), TOTAL, TOTAL, pressure);
    expect(score?.pressureDrag).toBeCloseTo(1.8, 9);
    expect(score?.frictionDrag).toBeCloseTo(1.2, 9);
    expect((score?.pressureDrag ?? 0) + (score?.frictionDrag ?? 0)).toBeCloseTo(score?.drag ?? 0, 12);
  });

  it("returns null instead of NaN when any recorded sample in the averaging window blew up", () => {
    const badDrag = ramp.slice();
    badDrag[TOTAL - 10] = Infinity;
    expect(scoreRun(badDrag, sine(50), TOTAL, TOTAL)).toBeNull();

    const badLift = sine(50);
    badLift[TOTAL / 2 + 5] = NaN;
    expect(scoreRun(ramp, badLift, TOTAL, TOTAL)).toBeNull();
  });
});
