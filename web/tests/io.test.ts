// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { shapeLink } from "../src/challenge.ts";
import { cargoOutline } from "../src/edit.ts";
import {
  DESIGN_FORMAT, DESIGN_VERSION, exportFileName, parseDesign, serializeDesignCsv, serializeDesignJson,
} from "../src/io.ts";
import { TUNNEL } from "../src/tunnel/config.ts";
import type { Point } from "../src/tunnel/types.ts";

describe("design import and export", () => {
  const sample = cargoOutline(16);

  it("round-trips a Tunnel-Taught JSON export with metadata and name intact", () => {
    const json = serializeDesignJson(sample, {
      name: "Slim Teardrop v2",
      practiceDrag: 1.0423,
      schoolGuess: 1.0512,
    });
    const raw = JSON.parse(json);
    expect(raw.format).toBe(DESIGN_FORMAT);
    expect(raw.version).toBe(DESIGN_VERSION);
    expect(raw.meta.pointsCount).toBe(16);
    expect(raw.meta.practiceDrag).toBe(1.0423);
    expect(raw.meta.schoolGuess).toBe(1.0512);

    const parsed = parseDesign(json, TUNNEL);
    expect(parsed.ok).toBe(true);
    if (parsed.ok) {
      expect(parsed.design.name).toBe("Slim Teardrop v2");
      expect(parsed.design.points).toEqual(sample);
    }
  });

  it("round-trips a CSV export and accepts .dat whitespace tables with a closing duplicate point", () => {
    const csv = serializeDesignCsv(sample, "Low Drag Foil");
    const fromCsv = parseDesign(csv, TUNNEL);
    expect(fromCsv.ok).toBe(true);
    if (fromCsv.ok) {
      expect(fromCsv.design.name).toBe("Low Drag Foil");
      expect(fromCsv.design.points).toEqual(sample);
    }

    const dat = [
      "Custom Airfoil",
      ...sample.map(([x, y]) => `${x}  ${y}`),
      `${sample[0][0]}  ${sample[0][1]}`,
    ].join("\n");
    const fromDat = parseDesign(dat, TUNNEL);
    expect(fromDat.ok).toBe(true);
    if (fromDat.ok) {
      expect(fromDat.design.name).toBe("Custom Airfoil");
      expect(fromDat.design.points).toEqual(sample);
    }
  });

  it("accepts raw JSON arrays, {x, y} objects, and #shape= share links", () => {
    const rawArr = parseDesign(JSON.stringify(sample), TUNNEL, "Fallback Name");
    expect(rawArr.ok).toBe(true);
    if (rawArr.ok) {
      expect(rawArr.design.name).toBe("Fallback Name");
      expect(rawArr.design.points).toEqual(sample);
    }

    const objArr = parseDesign(JSON.stringify(sample.map(([x, y]) => ({ x, y }))), TUNNEL);
    expect(objArr.ok).toBe(true);
    if (objArr.ok) {
      expect(objArr.design.points).toEqual(sample);
    }

    const link = shapeLink("https://zuhalsicimkaradavut.com/tunnel-taught/", sample);
    const fromLink = parseDesign(link, TUNNEL);
    expect(fromLink.ok).toBe(true);
    if (fromLink.ok) {
      expect(fromLink.design.points).toEqual(sample);
    }
  });

  it("rejects illegal designs with clear messages", () => {
    // Too few points.
    expect(parseDesign("[[1, 0], [-1, 0]]", TUNNEL).ok).toBe(false);

    // Too many points (> 64).
    const tooMany = cargoOutline(65);
    const overLimit = parseDesign(JSON.stringify(tooMany), TUNNEL);
    expect(overLimit.ok).toBe(false);
    if (!overLimit.ok) expect(overLimit.error).toMatch(/at most 64/);

    // Outside build box.
    const outside: Point[] = [[10, 0], [0, 1], [-1, 0], [0, -1]];
    const outRes = parseDesign(JSON.stringify(outside), TUNNEL);
    expect(outRes.ok).toBe(false);
    if (!outRes.ok) expect(outRes.error).toMatch(/outside the build box/);

    // Self-intersecting bowtie.
    const bowtie: Point[] = [[-1, -1], [1, 1], [1, -1], [-1, 1]];
    const crossRes = parseDesign(JSON.stringify(bowtie), TUNNEL);
    expect(crossRes.ok).toBe(false);
    if (!crossRes.ok) expect(crossRes.error).toMatch(/crosses itself/);

    // Does not enclose cargo (shifted completely to the right).
    const missesCargo: Point[] = [[2, -1], [4, -1], [4, 1], [2, 1]];
    const cargoRes = parseDesign(JSON.stringify(missesCargo), TUNNEL);
    expect(cargoRes.ok).toBe(false);
    if (!cargoRes.ok) expect(cargoRes.error).toMatch(/cargo/);

    // Malformed text.
    expect(parseDesign("hello world", TUNNEL).ok).toBe(false);
  });

  it("builds clean slugified download filenames", () => {
    expect(exportFileName("LFM3 1.7B", "json")).toBe("tunnel-taught-lfm3-1-7b.json");
    expect(exportFileName("Your shape", "csv")).toBe("tunnel-taught-your-shape.csv");
    expect(exportFileName(null, "json")).toBe("tunnel-taught-design.json");
  });
});
