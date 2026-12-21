// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { Entry } from "../board.ts";
import { placeOf, type Rung } from "../challenge.ts";
import challenge from "../data/challenge.json";
import exam from "../data/exam.json";
import { TUNNEL } from "../tunnel/config.ts";
import type { Point } from "../tunnel/types.ts";

export const NOT_AI = new Set(["random-search"]);
const UNLOCK_STORAGE_KEY = "tunnel-taught:best-own-drag";
const PLAYER_NAME_KEY = "tunnel-taught:player-name";
const BEST_RECORD_KEY = "tunnel-taught:best-own-record";
export const ATTEMPTS_KEY = "tunnel-taught:attempts";
export const LAST_OWN_DRAG_KEY = "tunnel-taught:last-own-drag";

export interface SavedRecord {
  outline: Point[];
  drag: number;
  pressureDrag?: number;
  frictionDrag?: number;
  liftSwing?: number;
  official?: { drag: number; spread: number } | null;
}

export function readPlayerName(): string {
  try {
    return (localStorage.getItem(PLAYER_NAME_KEY) ?? "").trim().slice(0, 32);
  } catch {
    return "";
  }
}

export function savePlayerName(name: string): void {
  try {
    localStorage.setItem(PLAYER_NAME_KEY, name.trim().slice(0, 32));
  } catch {
    // Ignore storage quota or privacy mode errors.
  }
}

export function readBestOwnDrag(): number | null {
  try {
    const raw = localStorage.getItem(UNLOCK_STORAGE_KEY);
    if (!raw) return null;
    const value = Number(raw);
    return Number.isFinite(value) && value > 0 ? value : null;
  } catch {
    return null;
  }
}

export function saveBestOwnDrag(drag: number): void {
  try {
    localStorage.setItem(UNLOCK_STORAGE_KEY, String(drag));
  } catch {
    // Private browsing or blocked storage: unlocks still persist for the current session.
  }
}

export function readNumberKey(key: string): number | null {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return null;
    const value = Number(raw);
    return Number.isFinite(value) && value >= 0 ? value : null;
  } catch {
    return null;
  }
}

export function saveNumberKey(key: string, value: number): void {
  try {
    localStorage.setItem(key, String(value));
  } catch {
    // Ignore storage errors.
  }
}

export function readSavedRecord(maxVertices = TUNNEL.maxVertices): SavedRecord | null {
  try {
    const raw = localStorage.getItem(BEST_RECORD_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SavedRecord>;
    if (
      !parsed || typeof parsed.drag !== "number" || !Number.isFinite(parsed.drag) || parsed.drag <= 0
      || !Array.isArray(parsed.outline) || parsed.outline.length < 3 || parsed.outline.length > maxVertices
    ) return null;
    const pts: Point[] = [];
    for (const p of parsed.outline) {
      if (!Array.isArray(p) || p.length !== 2 || typeof p[0] !== "number" || typeof p[1] !== "number") return null;
      if (!Number.isFinite(p[0]) || !Number.isFinite(p[1])) return null;
      pts.push([p[0], p[1]]);
    }
    return {
      outline: pts,
      drag: parsed.drag,
      pressureDrag: typeof parsed.pressureDrag === "number" ? parsed.pressureDrag : undefined,
      frictionDrag: typeof parsed.frictionDrag === "number" ? parsed.frictionDrag : undefined,
      liftSwing: typeof parsed.liftSwing === "number" ? parsed.liftSwing : undefined,
      official: parsed.official && typeof parsed.official.drag === "number" && typeof parsed.official.spread === "number"
        ? { drag: parsed.official.drag, spread: parsed.official.spread }
        : null,
    };
  } catch {
    return null;
  }
}

export function saveBestRecord(record: SavedRecord): void {
  try {
    localStorage.setItem(BEST_RECORD_KEY, JSON.stringify(record));
  } catch {
    // Ignore storage errors.
  }
}

/** "place 7 of 31, just behind Claude Opus (1.130)" */
export function placeText(drag: number, ladder: readonly Rung[]): string {
  const { place, of, ahead } = placeOf(drag, ladder);
  const behind = ahead
    ? ", just behind " + ahead.name + " (" + ahead.drag.toFixed(3) + ")"
    : ", ahead of every designer";
  return "place " + place + " of " + of + behind;
}

export function buildExamLadders() {
  const entries: Entry[] = exam.entries.map(entry => ({
    ...entry,
    points: entry.points && entry.points.map(([x, y]) => [x, y] as const),
  }));
  const bare = entries.find(candidate => candidate.id === "cargo");
  if (!bare) throw new Error("exam.json has no entry for the bare cargo.");

  const nameOf = new Map(entries.map(entry => [entry.id, entry.name]));
  const practiceLadder: Rung[] = entries
    .filter(entry => entry !== bare)
    .map(entry => ({ name: entry.name, drag: entry.drag }));
  const officialLadder: Rung[] = challenge.designers.map(row => {
    const name = nameOf.get(row.id);
    if (!name) throw new Error("exam.json has no name for " + row.id + " of challenge.json.");
    return { name, drag: row.median };
  });
  const bestAi = challenge.designers.find(row => !NOT_AI.has(row.id));
  if (!bestAi) throw new Error("challenge.json has no AI designer.");
  const bestPracticeAi = entries
    .filter(entry => entry !== bare && !NOT_AI.has(entry.id))
    .reduce((best, entry) => entry.drag < best.drag ? entry : best);

  const searchTries = challenge.search.tries.toLocaleString("en");
  const toBeatText = "Draw a body around the cargo. The AI to beat is the row “"
    + nameOf.get(bestAi.id) + "”, with a median official drag of " + bestAi.median.toFixed(3) + " over "
    + bestAi.scored + " attempts. Below that lies the long search: " + challenge.search.official.toFixed(3)
    + " after " + searchTries + " tunnel runs of an optimiser. The bare cargo is "
    + challenge.bare.official.toFixed(3) + ".";

  return {
    entries,
    bare,
    practiceLadder,
    officialLadder,
    bestAi,
    bestPracticeAi,
    toBeatText,
    examNote: exam.note,
    challenge,
  };
}
