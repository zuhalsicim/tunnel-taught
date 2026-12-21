// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { isUnlocked, unlockSummary, type Entry } from "../src/board.ts";

const makeEntry = (id: string, drag: number): Entry => ({
  id, name: id, drag, official: null, repeats: null, points: id === "cargo" ? null : [[1, 0], [-1, 1], [-1, -1]],
});

describe("progressive leaderboard shape unlocking", () => {
  const bare = makeEntry("cargo", 1.55);
  const weak = makeEntry("weak-ai", 1.40);
  const mid = makeEntry("mid-ai", 1.20);
  const top = makeEntry("top-ai", 1.11);
  const entries = [top, mid, weak, bare];
  const yours = makeEntry("you", 1.25);

  it("keeps all designers locked before the visitor measures a shape, while leaving bare cargo and yours open", () => {
    expect(isUnlocked(bare, bare, null, null)).toBe(true);
    expect(isUnlocked(yours, bare, yours, null)).toBe(true);
    expect(isUnlocked(weak, bare, null, null)).toBe(false);
    expect(isUnlocked(top, bare, null, null)).toBe(false);
    expect(unlockSummary(entries, bare, null)).toEqual({ unlocked: 0, total: 3, next: weak });
  });

  it("unlocks every designer whose drag the visitor has matched or beaten and points to the next milestone", () => {
    expect(isUnlocked(weak, bare, yours, 1.20)).toBe(true);
    expect(isUnlocked(mid, bare, yours, 1.20)).toBe(true);
    expect(isUnlocked(top, bare, yours, 1.20)).toBe(false);
    expect(unlockSummary(entries, bare, 1.20)).toEqual({ unlocked: 2, total: 3, next: top });
  });

  it("unlocks all designers once the visitor beats the leader", () => {
    expect(unlockSummary(entries, bare, 1.10)).toEqual({ unlocked: 3, total: 3, next: null });
  });
});
