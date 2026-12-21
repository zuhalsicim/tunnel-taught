// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { Score } from "./types.ts";

/**
 * Mean drag over the second half of the run, over whole shedding periods where there are any.
 * `recorded` of `total` samples have been written so far.
 */
export function scoreRun(
  drag: Float64Array,
  lift: Float64Array,
  recorded: number,
  total: number,
  pressure?: Float64Array,
): Score | null {
  const half = Math.floor(0.5 * total);
  if (recorded - half < 2) return null;

  let mean = 0;
  for (let i = half; i < recorded; i++) {
    if (!Number.isFinite(drag[i]) || !Number.isFinite(lift[i])) return null;
    if (pressure && !Number.isFinite(pressure[i])) return null;
    mean += lift[i];
  }
  mean /= recorded - half;

  // Each upward crossing of the lift through its mean starts a new shedding period. It happens between
  // two samples, and the time is read off the straight line between them: with whole samples the
  // mean jumped by a sample's worth of drag whenever a crossing moved across one.
  let low = Infinity, high = -Infinity, crossings = 0, first = 0, last = 0;
  for (let i = half; i < recorded; i++) {
    const c = lift[i] - mean;
    if (c < low) low = c;
    if (c > high) high = c;
    if (i + 1 < recorded && c < 0 && lift[i + 1] - mean >= 0) {
      last = i + c / (lift[i] - lift[i + 1]);
      if (crossings++ === 0) first = last;
    }
  }
  const swing = (high - low) / 2;
  // Cutting at whole periods keeps a half-finished one from tilting the mean.
  // A swing below 0.01 is ripple, not shedding, and has no periods to cut at.
  const shedding = crossings > 3 && swing > 0.01;
  const from = shedding ? first : half, to = shedding ? last : recorded - 1;
  const totalDrag = meanBetween(drag, from, to);
  if (!Number.isFinite(totalDrag)) return null;
  const pressureDrag = pressure ? meanBetween(pressure, from, to) : 0;
  return {
    drag: totalDrag,
    pressureDrag,
    frictionDrag: totalDrag - pressureDrag,
    liftMean: meanBetween(lift, from, to),
    liftSwing: swing,
    done: recorded >= total,
  };
}

/** Mean of a recorded history between two times in samples, along straight lines from sample to sample. */
function meanBetween(history: Float64Array, from: number, to: number): number {
  const at = (time: number) => {
    const i = Math.floor(time), part = time - i;
    // A whole sample is read alone. The one after it may not be recorded yet, and the arrays are reused
    // from run to run: what an unstable run left there is not a number.
    return part === 0 ? history[i] : history[i] + part * (history[i + 1] - history[i]);
  };
  let area = 0, before = from;
  for (let next = Math.floor(from) + 1; before < to; next++) {
    const after = Math.min(next, to);
    area += 0.5 * (at(before) + at(after)) * (after - before);
    before = after;
  }
  return area / (to - from);
}
