// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import weights from "../public/school/guesser.bin?inline";
import { COLUMNS, guess, picture, readGuesser, ROWS } from "../src/school.ts";
import checks from "../src/data/guesser-check.json";
import type { Outline } from "../src/tunnel/types.ts";

// guesser-check.json is written by school/train_guesser.py next to the weights: outlines, the number of body
// pixels Python drew for each, and the drag the trained model guessed in PyTorch. Vite hands over the weights
// as a data address of base64.
const bytes = Uint8Array.from(atob(weights.slice(weights.indexOf(",") + 1)), c => c.charCodeAt(0));
const model = readGuesser(new Float32Array(bytes.buffer));

describe("the drag guesser in the page", () => {
  it("draws the picture Python draws", () => {
    for (const check of checks) {
      const image = picture(check.points as unknown as Outline);
      expect(image.length).toBe(ROWS * COLUMNS);
      expect(image.reduce((sum, v) => sum + v, 0)).toBe(check.ones);
    }
  });

  it("guesses what the trained model guesses in PyTorch", () => {
    for (const check of checks) {
      expect(guess(model, picture(check.points as unknown as Outline))).toBeCloseTo(check.guess, 4);
    }
  });

  it("refuses weights of another shape", () => {
    expect(() => readGuesser(new Float32Array(10))).toThrow(/shorter/);
    const longer = new Float32Array(bytes.byteLength / 4 + 1);
    expect(() => readGuesser(longer)).toThrow(/more numbers/);
  });
});
