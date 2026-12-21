// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import page from "../index.html?raw";
import appDomSource from "../src/app/dom.ts?raw";
import drafterSource from "../src/drafter.ts?raw";
import drafterControllerSource from "../src/drafter/controller.ts?raw";
import drafterDomSource from "../src/drafter/dom.ts?raw";
import { computeGaugeView, nacaName, pointToSegmentDistance } from "../src/drafter/types.ts";
import {
  cargoOutline, holdsCargo, insertCorner, isSimple, mirrorPartners, removeCorner, smoothOutline,
} from "../src/edit.ts";
import mainSource from "../src/main.ts?raw";
import { TUNNEL } from "../src/tunnel/config.ts";
import type { Point } from "../src/tunnel/types.ts";

const TAGS: Record<string, string> = {
  HTMLAnchorElement: "a",
  HTMLButtonElement: "button",
  HTMLCanvasElement: "canvas",
  HTMLDetailsElement: "details",
  HTMLDialogElement: "dialog",
  HTMLInputElement: "input",
  HTMLOutputElement: "output",
  HTMLTextAreaElement: "textarea",
};

function tagOf(id: string, html = page): string | null {
  return html.match(new RegExp(String.raw`<(\w+)[^>]*\sid="${id}"`))?.[1] ?? null;
}

describe("the outline editor dialog and its controls", () => {
  it("has every element drafter and main look up, of the kind they expect", () => {
    const drafterAll = drafterSource + "\n" + drafterDomSource + "\n" + drafterControllerSource;
    const mainAll = mainSource + "\n" + appDomSource;
    for (const [label, source] of [["drafter", drafterAll], ["main", mainAll]] as const) {
      const asked = [...source.matchAll(/byId\("([\w-]+)", (\w+)\)/g)];
      expect(asked.length, label).toBeGreaterThan(15);
      for (const [, id, kind] of asked) {
        const tag = tagOf(id);
        expect(tag, `${label} #${id}`).not.toBeNull();
        if (TAGS[kind]) expect(tag, `${label} #${id}`).toBe(TAGS[kind]);
      }
    }
  });
});

describe("precision outline editor operations", () => {
  it("inserts symmetric pairs of corners when mirror lock is active and preserves legality", () => {
    const ring = cargoOutline(16);
    const partners = mirrorPartners(ring);
    expect(partners).not.toBeNull();
    const res = insertCorner(ring, 1, partners, TUNNEL.maxVertices);
    expect("outline" in res).toBe(true);
    if ("outline" in res) {
      expect(res.outline.length).toBe(18);
      expect(mirrorPartners(res.outline)).not.toBeNull();
      expect(isSimple(res.outline)).toBe(true);
      expect(holdsCargo(res.outline)).toBe(true);
    }
  });

  it("refuses to exceed maxVertices when inserting", () => {
    const ring = cargoOutline(16);
    const res = insertCorner(ring, 0, mirrorPartners(ring), 17);
    expect("error" in res).toBe(true);
  });

  it("removes symmetric pairs cleanly and refuses to drop below three corners or cut the cargo", () => {
    const tightRing = cargoOutline(16);
    const cutsCargo = removeCorner(tightRing, 1, mirrorPartners(tightRing));
    expect("error" in cutsCargo).toBe(true);

    const wideRing: Point[] = tightRing.map(([x, y]) => [Math.round(x * 2000) / 1000, Math.round(y * 2000) / 1000]);
    const res = removeCorner(wideRing, 1, mirrorPartners(wideRing));
    expect("outline" in res).toBe(true);
    if ("outline" in res) {
      expect(res.outline.length).toBe(14);
      expect(mirrorPartners(res.outline)).not.toBeNull();
      expect(holdsCargo(res.outline)).toBe(true);
    }
    const triangle: Point[] = [[2, 0], [-2, 1.5], [-2, -1.5]];
    const bad = removeCorner(triangle, 0, null);
    expect("error" in bad).toBe(true);
  });

  it("smooths a kinked outline while keeping mirror symmetry, box bounds, and cargo clearance", () => {
    const kinked: Point[] = [
      [2.5, 0],
      [1.2, 1.4],
      [0.4, 0.7],
      [-0.8, 1.1],
      [-1.4, 0],
      [-0.8, -1.1],
      [0.4, -0.7],
      [1.2, -1.4],
    ];
    const partners = mirrorPartners(kinked);
    expect(partners).not.toBeNull();
    const res = smoothOutline(kinked, TUNNEL, partners, 0.3);
    expect(res.changed).toBe(true);
    expect(mirrorPartners(res.outline)).not.toBeNull();
    expect(isSimple(res.outline)).toBe(true);
    expect(holdsCargo(res.outline)).toBe(true);
    expect(res.outline[1][1]).toBeLessThan(kinked[1][1]);
  });

  it("computes gauge view percentages, NACA labels, and point-to-segment distance accurately", () => {
    expect(nacaName({ thickness: 0.12, camber: 0, camberAt: 0.4 })).toBe("NACA 0012");
    expect(nacaName({ thickness: 0.15, camber: 0.02, camberAt: 0.4 })).toBe("NACA 2415");
    expect(pointToSegmentDistance(1, 3, 0, 0, 4, 0)).toBeCloseTo(3, 6);

    const targets = { bare: 1.551, bestAi: 1.127, bestAiName: "Claude Fable", search: 1.11 };
    const unavailable = computeGaugeView(null, targets);
    expect(unavailable.markerHidden).toBe(true);
    expect(unavailable.valueText).toBe("–");

    const beating = computeGaugeView(1.115, targets);
    expect(beating.better).toBe(true);
    expect(beating.markerHidden).toBe(false);
    expect(beating.statusText).toContain("below Claude Fable");
  });
});
