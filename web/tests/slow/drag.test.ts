// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Two full measurements on the processor, checked against the drag the referee gave the same shapes.
import { describe, expect, it } from "vitest";
import { TUNNEL } from "../../src/tunnel/config.ts";
import { makeCpuTunnel } from "../../src/tunnel/cpu.ts";
import type { Outline } from "../../src/tunnel/types.ts";

// A short nose in front of the cargo and a long tail behind it.
const NOSE_TAIL: Outline = [[4, 0], [0.0625, 0.4961], [-0.2083, 0.4545], [-1.2, 0], [-0.2083, -0.4545], [0.0625, -0.4961]];

function measureDrag(outline: Outline | null): number {
  const tunnel = makeCpuTunnel(TUNNEL);
  tunnel.setShape(outline);
  for (let s = 0; s < tunnel.steps; s++) {
    if (!tunnel.step()) throw new Error(`The flow blew up at step ${s}.`);
  }
  const score = tunnel.score();
  if (!score?.done) throw new Error("The measurement did not finish.");
  return score.drag;
}

describe("drag measured by the processor tunnel", () => {
  it("is 1.5513 for the bare cargo", () => {
    expect(Math.abs(measureDrag(null) - 1.5513)).toBeLessThan(0.001);
  });

  it("is 1.1516 for the nose and tail", () => {
    expect(Math.abs(measureDrag(NOSE_TAIL) - 1.1516)).toBeLessThan(0.001);
  });
});
