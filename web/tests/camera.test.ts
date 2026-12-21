// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import {
  buildLlmChallengePrompt, clampCamera, focusOn, funPreset, identityCamera,
  mirrorHalfStroke, panBy, rescaleCamera, zoomAt,
} from "../src/camera.ts";
import { holdsCargo, isSimple, mirrorPartners } from "../src/edit.ts";
import { TUNNEL } from "../src/tunnel/config.ts";
import type { Point } from "../src/tunnel/types.ts";

describe("camera math", () => {
  it("clamps zoom and pan so the tunnel always fills the viewport", () => {
    expect(clampCamera({ zoom: 0.4, tx: 50, ty: -40 }, 1000, 500)).toEqual(identityCamera());
    expect(clampCamera({ zoom: 2, tx: 200, ty: -900 }, 1000, 500)).toEqual({ zoom: 2, tx: 0, ty: -500 });
  });

  it("keeps the anchored screen pixel pinned when zooming", () => {
    const start = identityCamera();
    const next = zoomAt(start, 2, 250, 250, 1000, 500);
    expect(next.zoom).toBe(2);
    // Point at (250, 250) in world space maps back to (250, 250).
    expect((250 - next.tx) / next.zoom).toBeCloseTo(250, 6);
    expect((250 - next.ty) / next.zoom).toBeCloseTo(250, 6);
  });

  it("focuses the cargo region cleanly and pans/rescales inside bounds", () => {
    const focused = focusOn(1000, 500, TUNNEL, 0.9, 0, 2.2);
    expect(focused.zoom).toBe(2.2);
    expect(focused.tx).toBeLessThanOrEqual(0);
    expect(focused.tx).toBeGreaterThanOrEqual(1000 - 2200);
    const panned = panBy(focused, 5000, -5000, 1000, 500);
    expect(panned.tx).toBe(0);
    expect(panned.ty).toBe(500 - 500 * 2.2);
    const resized = rescaleCamera(focused, 1000, 500, 500, 250);
    expect(resized.zoom).toBe(2.2);
    expect(resized.tx).toBeCloseTo(focused.tx / 2, 6);
  });
});

describe("mirrorHalfStroke", () => {
  it("turns a top-half curve into a closed symmetric fairing around the cargo", () => {
    const half: Point[] = [[-1.3, 0.05], [-0.6, 0.58], [0, 0.64], [0.8, 0.54], [2.2, 0.22], [3.0, 0.02]];
    const outline = mirrorHalfStroke(half, TUNNEL);
    expect(outline).not.toBeNull();
    expect(outline!.length).toBeLessThanOrEqual(TUNNEL.maxVertices);
    expect(holdsCargo(outline!)).toBe(true);
    expect(isSimple(outline!)).toBe(true);
    expect(mirrorPartners(outline!)).not.toBeNull();
  });

  it("works identically when drawn along the bottom half from tail to nose", () => {
    const bottomBackwards: Point[] = [[2.8, -0.04], [1.6, -0.35], [0.1, -0.62], [-0.8, -0.52], [-1.3, -0.04]];
    const outline = mirrorHalfStroke(bottomBackwards, TUNNEL);
    expect(outline).not.toBeNull();
    expect(holdsCargo(outline!)).toBe(true);
    expect(isSimple(outline!)).toBe(true);
    expect(mirrorPartners(outline!)).not.toBeNull();
  });
});

describe("fun presets and LLM challenge prompt", () => {
  it("builds valid wall, reverse, and randomized fairings inside the build box", () => {
    for (const kind of ["wall", "reverse", "random"] as const) {
      const outline = funPreset(kind, TUNNEL, () => 0.42);
      expect(holdsCargo(outline), kind).toBe(true);
      expect(isSimple(outline), kind).toBe(true);
      expect(mirrorPartners(outline), kind).not.toBeNull();
      expect(outline.length, kind).toBeLessThanOrEqual(TUNNEL.maxVertices);
      for (const [x, y] of outline) {
        expect(x).toBeGreaterThanOrEqual(TUNNEL.xMin);
        expect(x).toBeLessThanOrEqual(TUNNEL.xMax);
        expect(Math.abs(y)).toBeLessThanOrEqual(TUNNEL.yMax);
      }
    }
  });

  it("produces a clear prompt matching the tunnel bounds and cargo radius", () => {
    const prompt = buildLlmChallengePrompt(TUNNEL);
    expect(prompt).toContain(`${TUNNEL.xMin} <= x <= ${TUNNEL.xMax}`);
    expect(prompt).toContain("radius 0.50");
    expect(prompt).toContain("1.117");
    expect(prompt).not.toContain("\u2014");
  });
});
