import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { COLUMNS, guess, picture, readGuesser, ROWS } from "../src/school.ts";
import type { Outline } from "../src/tunnel/types.ts";

// Written by school/train_guesser.py next to the weights: outlines, the number of body pixels Python drew for
// each, and the drag the trained model guessed in PyTorch.
const checks: { points: [number, number][]; ones: number; guess: number }[] = JSON.parse(
  readFileSync(new URL("../src/data/guesser-check.json", import.meta.url), "utf8"),
);
const bytes = readFileSync(new URL("../public/school/guesser.bin", import.meta.url));
const model = readGuesser(new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4));

describe("the drag guesser in the page", () => {
  it("draws the picture Python draws", () => {
    for (const check of checks) {
      const image = picture(check.points as Outline);
      expect(image.length).toBe(ROWS * COLUMNS);
      expect(image.reduce((sum, v) => sum + v, 0)).toBe(check.ones);
    }
  });

  it("guesses what the trained model guesses in PyTorch", () => {
    for (const check of checks) {
      expect(guess(model, picture(check.points as Outline))).toBeCloseTo(check.guess, 4);
    }
  });

  it("refuses weights of another shape", () => {
    expect(() => readGuesser(new Float32Array(10))).toThrow(/shorter/);
    const longer = new Float32Array(bytes.byteLength / 4 + 1);
    expect(() => readGuesser(longer)).toThrow(/more numbers/);
  });
});
