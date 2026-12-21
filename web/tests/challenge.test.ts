// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import fc from "fast-check";
import { describe, expect, it } from "vitest";
import { askDesk, placeOf, readDeskEvents, readShapeLink, shapeLink } from "../src/challenge.ts";
import challenge from "../src/data/challenge.json";
import exam from "../src/data/exam.json";
import { resample } from "../src/draw.ts";
import { TUNNEL } from "../src/tunnel/config.ts";
import type { Point } from "../src/tunnel/types.ts";

const weeklyRuns = Number(import.meta.env.VITE_FUZZ_RUNS ?? 0);
fc.configureGlobal(weeklyRuns > 0 ? { numRuns: weeklyRuns } : { numRuns: 100, seed: 2026 });

const ladder = [{ name: "b", drag: 1.2 }, { name: "a", drag: 1.1 }, { name: "c", drag: 1.3 }];

describe("a place on a ladder", () => {
  it("counts the designers with less drag, and a tie goes to the designer", () => {
    expect(placeOf(1.0, ladder)).toEqual({ place: 1, of: 4, ahead: null });
    expect(placeOf(1.15, ladder)).toEqual({ place: 2, of: 4, ahead: ladder[1] });
    expect(placeOf(1.2, ladder)).toEqual({ place: 3, of: 4, ahead: ladder[0] });
    expect(placeOf(2, ladder)).toEqual({ place: 4, of: 4, ahead: ladder[2] });
  });
});

describe("the ladders of the page", () => {
  it("hold the same designers under both judges", () => {
    // exam.json shows the middle attempt of every designer with a score, challenge.json its median; both
    // are written from the same board, so a designer on one and not on the other means one is stale.
    expect(exam.entries.filter(entry => entry.id !== "cargo").map(entry => entry.id))
      .toEqual(challenge.designers.map(row => row.id));
    expect(exam.entries[0].official?.drag).toBe(challenge.bare.official);
  });
});

const answer = { ok: true, drag: 1.1053, spread: 0.0078, drag_by_position: [1.1082, 1.1004, 1.1071, 1.1058], judge: 2, card: "NVIDIA RTX PRO 6000", seconds: 4.8 };
const complete = "event: generating\ndata: null\n\nevent: complete\ndata: " + JSON.stringify([answer]) + "\n\n";

describe("the official desk's answer", () => {
  it("is read from the last event of the call", () => {
    expect(readDeskEvents(complete)).toEqual({ ok: true, drag: 1.1053, spread: 0.0078, judge: 2 });
  });

  it("passes on a refusal of the outline and a refusal of card time with their reasons", () => {
    const refused = "event: complete\ndata: " + JSON.stringify([{ ok: false, error: "the outline crosses itself" }]);
    expect(readDeskEvents(refused)).toEqual({ ok: false, error: "the outline crosses itself" });
    // As Hugging Face sent it on 7 December 2026 to an address whose allowance was used up.
    const quota = 'event: error\ndata: {"error": "You have exceeded your ZeroGPU runs limit.", "duration": 10, "visible": true}';
    expect(readDeskEvents(quota)).toEqual({ ok: false, error: "You have exceeded your ZeroGPU runs limit." });
    expect(readDeskEvents("event: error\ndata: null")).toEqual({ ok: false, error: "the desk gave no reason" });
  });

  it("is no score for whatever else comes back", () => {
    fc.assert(fc.property(fc.string(), stream => {
      const read = readDeskEvents(stream);
      return read.ok ? Number.isFinite(read.drag) : typeof read.error === "string";
    }));
    expect(readDeskEvents("event: complete\ndata: [{\"ok\": true, \"drag\": \"1.1\"}]").ok).toBe(false);
  });

  it("comes through the two requests of a Gradio call", async () => {
    const asked: string[] = [];
    const fake = (async (url: string | URL | Request) => {
      asked.push(String(url));
      return asked.length === 1 ? Response.json({ event_id: "e1" }) : new Response(complete);
    }) as typeof fetch;
    expect(await askDesk([[0, 1], [1, 0], [0, -1]], fake)).toEqual({ ok: true, drag: 1.1053, spread: 0.0078, judge: 2 });
    expect(asked[1]).toMatch(/\/gradio_api\/call\/score\/e1$/);
    const offline = (async () => { throw new TypeError("offline"); }) as typeof fetch;
    expect(await askDesk(null, offline)).toEqual({ ok: false, error: "the desk could not be reached" });
  });
});

const inBox: fc.Arbitrary<Point> = fc.tuple(
  fc.double({ min: TUNNEL.xMin, max: TUNNEL.xMax, noNaN: true }),
  fc.double({ min: -TUNNEL.yMax, max: TUNNEL.yMax, noNaN: true }),
);

describe("a shared link", () => {
  it("carries the outline the pen drew, to the digit", () => {
    fc.assert(fc.property(fc.array(inBox, { minLength: 8, maxLength: 40 }), stroke => {
      const outline = resample(stroke, TUNNEL.maxVertices);
      const link = shapeLink("https://example.org/tunnel/?cpu#old", outline);
      // A link writes -0 as 0, which is the same place in the tunnel.
      expect(readShapeLink(new URL(link).hash, TUNNEL)).toEqual(outline.map(([x, y]) => [x + 0, y + 0]));
    }));
  });

  it("puts nothing into the tunnel that the pen could not have drawn", () => {
    fc.assert(fc.property(fc.oneof(fc.string(), fc.string().map(text => "#shape=" + text)), hash => {
      const outline = readShapeLink(hash, TUNNEL);
      return outline === null || (outline.length >= 3 && outline.length <= TUNNEL.maxVertices
        && outline.every(([x, y]) => x >= TUNNEL.xMin && x <= TUNNEL.xMax && Math.abs(y) <= TUNNEL.yMax));
    }));
    expect(readShapeLink("#shape=0,1;1,0;0,", TUNNEL)).toBeNull();
    expect(readShapeLink("#shape=0,1;1,0;99,0", TUNNEL)).toBeNull();
    expect(readShapeLink("#shape=0,1;1,0;0,-1", TUNNEL)).toEqual([[0, 1], [1, 0], [0, -1]]);
  });
});
