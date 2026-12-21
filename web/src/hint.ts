// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// "Where to push": how much the school's guess of the drag changes when one corner moves straight out of
// the shape or into it. A hint from the guesser, never a measurement: the tunnel has not seen these shapes.
import { clampToBox, moveCorner, moveProblem, round3 } from "./edit.ts";
import type { Outline, Point, TunnelConfig } from "./tunnel/types.ts";

/**
 * How far a corner is pushed each way, in cargo diameters. The guesser sees the shape as a picture of 16
 * pixels per diameter, and a push of less than a pixel can leave the picture as it was; 0.08 is 1.3 pixels.
 */
export const PUSH = 0.08;

/** Twice the signed area of the outline: positive when its corners run counter-clockwise. */
function signedArea(outline: Outline): number {
  let sum = 0;
  for (let a = 0; a < outline.length; a++) {
    const [x1, y1] = outline[a], [x2, y2] = outline[(a + 1) % outline.length];
    sum += x1 * y2 - x2 * y1;
  }
  return sum;
}

/**
 * The outward direction at each corner: square to the line between its two neighbours, pointing out of the
 * shape. Null at a corner whose neighbours lie on top of each other.
 */
export function outwardNormals(outline: Outline): (Point | null)[] {
  const turn = signedArea(outline) >= 0 ? 1 : -1;
  return outline.map((_, a) => {
    const before = outline[(a + outline.length - 1) % outline.length], after = outline[(a + 1) % outline.length];
    const tx = after[0] - before[0], ty = after[1] - before[1], length = Math.hypot(tx, ty);
    return length === 0 ? null : [turn * ty / length, -turn * tx / length];
  });
}

/** What the guesser says about pushing one corner. */
export interface Push {
  /** Change of the guessed drag per diameter the corner moves outwards. */
  slope: number;
  /** Whether the corner may move outwards, and inwards, without breaking a rule or leaving the build box. */
  out: boolean;
  in: boolean;
}

/**
 * Change of the guessed drag per diameter that corner `index` moves outwards, with its mirror partner when
 * `partners` is given, as the panel would move them. A central difference of two pushes; one-sided when the
 * other push would break a rule the outline keeps or leave the build box, where the panel would hold the
 * point; null when both would, or the corner has no direction.
 */
export function sensitivity(
  outline: Outline,
  index: number,
  partners: readonly number[] | null,
  guessOf: (outline: Outline) => number,
  config: TunnelConfig,
): Push | null {
  const normal = outwardNormals(outline)[index];
  if (!normal) return null;
  const [x, y] = outline[index];
  const push = (sign: 1 | -1) => {
    const moved = moveCorner(outline, index, [round3(x + sign * PUSH * normal[0]), round3(y + sign * PUSH * normal[1])], partners);
    const outside = moved.some(point => clampToBox(point, config).held);
    return outside || moveProblem(outline, moved) ? null : moved;
  };
  const out = push(1), inward = push(-1);
  const slope = out && inward ? (guessOf(out) - guessOf(inward)) / (2 * PUSH)
    : out ? (guessOf(out) - guessOf(outline)) / PUSH
      : inward ? (guessOf(outline) - guessOf(inward)) / PUSH : null;
  return slope === null ? null : { slope, out: out !== null, in: inward !== null };
}

// The ends of the one colour scale of the hint: the paper of a plain handle, and a deep blue.
const LOW = [243, 240, 232], HIGH = [31, 78, 156];

/** The handle colour for a share of the largest change on the outline, 0 to 1. */
export function shade(share: number): string {
  const t = Math.max(0, Math.min(1, share));
  const [r, g, b] = LOW.map((low, k) => Math.round(low + t * (HIGH[k] - low)));
  return `rgb(${r}, ${g}, ${b})`;
}
