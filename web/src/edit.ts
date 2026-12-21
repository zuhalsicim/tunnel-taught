// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// The geometry of the Design panel: moving one corner of an outline, exactly and without breaking it, and
// the list of moves that undo walks back through. Nothing here touches the page.
import { isInside } from "./tunnel/lattice.ts";
import type { Outline, Point, TunnelConfig } from "./tunnel/types.ts";

/**
 * Coordinates are kept in thousandths of a cargo diameter, as the pen writes them. A step is counted in
 * whole thousandths and added to the rounded value, so a nudge of 0.01 moves a corner by exactly 0.01 and
 * not by 0.01 plus whatever the last binary digit of the old value held.
 */
const PER_UNIT = 1000;

export function round3(value: number): number {
  return Math.round(value * PER_UNIT) / PER_UNIT;
}

/** The three nudge sizes in thousandths: an arrow key alone, with Shift, with Alt. */
export const STEP = { plain: 10, coarse: 100, fine: 1 } as const;
export type StepSize = keyof typeof STEP;

/** The size of a step in cargo diameters, for the line that names it. */
export function stepLength(size: StepSize): number {
  return STEP[size] / PER_UNIT;
}

/**
 * A coordinate moved by `steps` steps of the given size, exactly. A coordinate finer than a thousandth,
 * which a typed link can carry, is moved by the step as it is and not first rounded, so that a nudge
 * never moves a point by more or less than the panel says, and no steps leave it where it was.
 */
export function nudged(value: number, steps: number, size: StepSize): number {
  if (steps === 0) return value;
  if (round3(value) !== value) return value + steps * STEP[size] / PER_UNIT;
  return (Math.round(value * PER_UNIT) + steps * STEP[size]) / PER_UNIT;
}

/**
 * The starting outline around the bare cargo: `count` corners on a circle just wide enough that every edge
 * stays outside the cargo, the first one straight downwind. An even count puts each corner opposite its
 * mirror image, so the outline is symmetric about the wind axis.
 */
export function cargoOutline(count: number): Point[] {
  // The edges of a regular polygon touch the circle when the corners lie at 0.5 / cos(pi / count). The
  // extra 0.002 keeps rounding to thousandths from pulling an edge into the cargo.
  const radius = 0.5 / Math.cos(Math.PI / count) + 0.002;
  return Array.from({ length: count }, (_, k): Point => {
    const angle = 2 * Math.PI * k / count;
    // "+ 0" turns the -0 of rounding a tiny negative number into 0, which reads the same in a link.
    return [round3(radius * Math.cos(angle)) + 0, round3(radius * Math.sin(angle)) + 0];
  });
}

/** A corner in polar form around the cargo centre: distance, and angle in degrees from downwind, counter-clockwise. */
export function toPolar([x, y]: Point): { r: number; theta: number } {
  return { r: Math.hypot(x, y), theta: Math.atan2(y, x) * 180 / Math.PI };
}

export function fromPolar(r: number, theta: number): Point {
  // Whole turns first: a typed angle as large as 1e308 would overflow on its way to radians.
  const angle = (theta % 360) * Math.PI / 180;
  return [round3(r * Math.cos(angle)) + 0, round3(r * Math.sin(angle)) + 0];
}

/** Whether two outlines have the same corners in the same order. */
export function sameCorners(a: Outline, b: Outline): boolean {
  return a.length === b.length && a.every((p, k) => p[0] === b[k][0] && p[1] === b[k][1]);
}

/** A point held inside the build box. Says whether it had to be held. */
export function clampToBox([x, y]: Point, config: TunnelConfig): { point: Point; held: boolean } {
  const cx = Math.max(config.xMin, Math.min(config.xMax, x));
  const cy = Math.max(-config.yMax, Math.min(config.yMax, y));
  return { point: [cx, cy], held: cx !== x || cy !== y };
}

// Below this a cross product counts as zero: three corners on one line. Coordinates are thousandths, so a
// true cross product is either zero or at least of the order of 1e-6.
const ON_LINE = 1e-12;

function cross(o: Point, a: Point, b: Point): number {
  return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
}

/** Whether q, known to lie on the line through p and r, lies between them. */
function between(p: Point, q: Point, r: Point): boolean {
  return Math.min(p[0], r[0]) <= q[0] && q[0] <= Math.max(p[0], r[0])
    && Math.min(p[1], r[1]) <= q[1] && q[1] <= Math.max(p[1], r[1]);
}

/** Whether the segments ab and cd share a point, ends and touching included. */
function segmentsMeet(a: Point, b: Point, c: Point, d: Point): boolean {
  const d1 = cross(c, d, a), d2 = cross(c, d, b), d3 = cross(a, b, c), d4 = cross(a, b, d);
  const side = (v: number) => Math.abs(v) <= ON_LINE ? 0 : Math.sign(v);
  const s1 = side(d1), s2 = side(d2), s3 = side(d3), s4 = side(d4);
  if (s1 * s2 < 0 && s3 * s4 < 0) return true;
  return (s1 === 0 && between(c, a, d)) || (s2 === 0 && between(c, b, d))
    || (s3 === 0 && between(a, c, b)) || (s4 === 0 && between(a, d, b));
}

/**
 * Whether the outline runs around once without touching itself: no two edges that do not follow each other
 * meet, and no edge folds straight back over the one before it. A corner placed on its neighbour makes an
 * edge of no length; it is left out, since the outline is the same with one corner fewer.
 */
export function isSimple(outline: Outline): boolean {
  const corners = outline.filter((p, a) => {
    const q = outline[(a + 1) % outline.length];
    return p[0] !== q[0] || p[1] !== q[1];
  });
  const m = corners.length;
  if (m < 3) return false;
  for (let a = 0; a < m; a++) {
    const p = corners[a], q = corners[(a + 1) % m], r = corners[(a + 2) % m];
    const dot = (q[0] - p[0]) * (r[0] - q[0]) + (q[1] - p[1]) * (r[1] - q[1]);
    if (Math.abs(cross(p, q, r)) <= ON_LINE && dot < 0) return false;
    // Every later edge that shares no corner with this one; the last edge shares the first corner.
    for (let b = a + 2; b < m - (a === 0 ? 1 : 0); b++) {
      if (segmentsMeet(p, q, corners[b], corners[(b + 1) % m])) return false;
    }
  }
  return true;
}

/** Distance from the cargo centre to the segment ab. */
function distanceFromCentre(a: Point, b: Point): number {
  const ex = b[0] - a[0], ey = b[1] - a[1];
  const length2 = ex * ex + ey * ey;
  const t = length2 === 0 ? 0 : Math.max(0, Math.min(1, -(a[0] * ex + a[1] * ey) / length2));
  return Math.hypot(a[0] + t * ex, a[1] + t * ey);
}

export const CARGO_RADIUS = 0.5;
// An edge that touches the cargo still holds it: a tangent of the starting outline is not a cut.
const TOUCH = 1e-9;

/** The distance from the cargo centre to the nearest edge of the outline. */
export function clearance(outline: Outline): number {
  let nearest = Infinity;
  for (let a = 0; a < outline.length; a++) {
    nearest = Math.min(nearest, distanceFromCentre(outline[a], outline[(a + 1) % outline.length]));
  }
  return nearest;
}

/** Whether the whole cargo lies inside the outline: its centre inside, and no edge cutting into it. */
export function holdsCargo(outline: Outline): boolean {
  return outline.length >= 3 && isInside(outline, 0, 0) && clearance(outline) >= CARGO_RADIUS - TOUCH;
}

/**
 * Why a move may not be made, or null when it may. The panel never breaks a rule that the outline keeps: an
 * outline drawn by hand that already crosses itself or cuts into the cargo can still be edited, and every
 * edit that mends it is kept, but no edit takes a rule away from an outline that has it.
 */
export function moveProblem(before: Outline, after: Outline): string | null {
  if (isSimple(before) && !isSimple(after)) return "That would make the outline cross itself.";
  if (holdsCargo(before) && !holdsCargo(after)) return "That would cut into the cargo.";
  return null;
}

/** How close a corner has to lie to another's mirror image to count as its partner, in cargo diameters. */
const MIRROR_TOLERANCE = 0.0015;

/**
 * For each corner, the corner that mirrors it across the wind axis (y = 0); a corner on the axis is its own
 * partner. Null when the outline is not symmetric, so that the mirror lock cannot be turned on for it.
 */
export function mirrorPartners(outline: Outline): number[] | null {
  // Each corner is paired once, with the nearest corner to its mirror image that is not paired yet: two
  // corners that a move has put on the same spot of the axis then keep one partner each.
  const partners = new Array<number>(outline.length).fill(-1);
  for (let a = 0; a < outline.length; a++) {
    if (partners[a] >= 0) continue;
    const [x, y] = outline[a];
    let best = -1, bestDistance = MIRROR_TOLERANCE;
    for (let b = 0; b < outline.length; b++) {
      if (partners[b] >= 0) continue;
      const distance = Math.hypot(outline[b][0] - x, outline[b][1] + y);
      if (distance <= bestDistance) {
        best = b;
        bestDistance = distance;
      }
    }
    if (best < 0) return null;
    partners[a] = best;
    partners[best] = a;
  }
  return partners;
}

/**
 * The outline with corner `index` at `to`. With `partners`, the mirror partner goes to the mirror image of
 * `to`, and a corner on the wind axis stays on it.
 */
export function moveCorner(outline: Outline, index: number, to: Point, partners: readonly number[] | null): Point[] {
  const next = outline.map((p): Point => [p[0], p[1]]);
  const partner = partners ? partners[index] : -1;
  if (partner === index) {
    next[index] = [to[0], 0];
  } else {
    next[index] = [to[0], to[1]];
    // 0 - y and not -y: a corner on the axis gets 0, not -0.
    if (partner >= 0) next[partner] = [to[0], 0 - to[1]];
  }
  return next;
}

/**
 * Inserts a new corner at the midpoint of edge `edgeIndex -> edgeIndex + 1`.
 * When `partners` is given (mirror lock), also inserts the mirrored midpoint on the partner edge so the
 * outline stays symmetric about the wind axis.
 */
export function insertCorner(
  outline: Outline,
  edgeIndex: number,
  partners: readonly number[] | null,
  maxVertices: number,
): { outline: Point[]; picked: number } | { error: string } {
  const n = outline.length;
  if (edgeIndex < 0 || edgeIndex >= n) return { error: "Pick an edge first." };
  const nextIdx = (edgeIndex + 1) % n;
  const a = outline[edgeIndex], b = outline[nextIdx];
  const mid: Point = [round3((a[0] + b[0]) / 2) + 0, round3((a[1] + b[1]) / 2) + 0];

  const inserts: { after: number; point: Point }[] = [{ after: edgeIndex, point: mid }];
  if (partners) {
    const pA = partners[edgeIndex], pB = partners[nextIdx];
    const isMirrorSelfEdge = pA === nextIdx && pB === edgeIndex;
    if (isMirrorSelfEdge) {
      inserts[0] = { after: edgeIndex, point: [mid[0], 0] };
    } else if ((pB + 1) % n === pA) {
      inserts.push({ after: pB, point: [mid[0], 0 - mid[1]] });
    } else if ((pA + 1) % n === pB) {
      inserts.push({ after: pA, point: [mid[0], 0 - mid[1]] });
    }
  }
  if (n + inserts.length > maxVertices) {
    return { error: `An outline can have at most ${maxVertices} points.` };
  }

  // Insert in descending index order so earlier indices do not shift.
  const next = outline.map((p): Point => [p[0], p[1]]);
  const sorted = [...inserts].sort((u, v) => v.after - u.after);
  for (const ins of sorted) {
    next.splice(ins.after + 1, 0, ins.point);
  }
  const problem = moveProblem(outline, next);
  if (problem) return { error: problem };
  const addedBefore = inserts.filter(ins => ins.after < edgeIndex).length;
  return { outline: next, picked: edgeIndex + 1 + addedBefore };
}

/**
 * Removes corner `index` (and its mirror partner when `partners` is given and distinct), provided at least
 * three corners remain and no rule is broken.
 */
export function removeCorner(
  outline: Outline,
  index: number,
  partners: readonly number[] | null,
): { outline: Point[]; picked: number | null } | { error: string } {
  const n = outline.length;
  if (index < 0 || index >= n) return { error: "Pick a point first." };
  const drop = new Set<number>([index]);
  if (partners && partners[index] >= 0) drop.add(partners[index]);
  if (n - drop.size < 3) return { error: "An outline needs at least three points." };
  const next = outline.filter((_, k) => !drop.has(k)).map((p): Point => [p[0], p[1]]);
  const problem = moveProblem(outline, next);
  if (problem) return { error: problem };
  return { outline: next, picked: next.length > 0 ? Math.min(index, next.length - 1) : null };
}

/**
 * One gentle fairing pass: moves each corner `strength` of the way toward the midpoint of its two neighbours,
 * clamped to the build box and respecting mirror symmetry when `partners` is given. Corners whose move would
 * cut into the cargo or cross the outline are left in place.
 */
export function smoothOutline(
  outline: Outline,
  config: TunnelConfig,
  partners: readonly number[] | null,
  strength = 0.25,
): { outline: Point[]; changed: boolean } {
  const n = outline.length;
  if (n < 3) return { outline: outline.map(p => [p[0], p[1]]), changed: false };
  const target = outline.map((p, k): Point => {
    const prev = outline[(k - 1 + n) % n];
    const next = outline[(k + 1) % n];
    const mx = (prev[0] + next[0]) / 2;
    const my = (prev[1] + next[1]) / 2;
    const raw: Point = [round3(p[0] + strength * (mx - p[0])) + 0, round3(p[1] + strength * (my - p[1])) + 0];
    const clamped = clampToBox(raw, config).point;
    if (partners && partners[k] === k) return [clamped[0], 0];
    return clamped;
  });
  // Enforce exact mirror pairing before testing legality.
  if (partners) {
    for (let k = 0; k < n; k++) {
      const p = partners[k];
      if (p > k) {
        const ax = round3((target[k][0] + target[p][0]) / 2) + 0;
        const ay = round3((target[k][1] - target[p][1]) / 2) + 0;
        const clamped = clampToBox([ax, ay], config).point;
        target[k] = clamped;
        target[p] = [clamped[0], 0 - clamped[1]];
      }
    }
  }
  if (!moveProblem(outline, target)) {
    return { outline: target, changed: !sameCorners(outline, target) };
  }
  // Fallback: apply per-corner (and mirror partner) only where legal, so safe corners still fair cleanly.
  let current = outline.map((p): Point => [p[0], p[1]]);
  const done = new Set<number>();
  for (let k = 0; k < n; k++) {
    if (done.has(k)) continue;
    done.add(k);
    if (partners && partners[k] >= 0) done.add(partners[k]);
    const candidate = moveCorner(current, k, target[k], partners);
    if (!moveProblem(current, candidate)) current = candidate;
  }
  return { outline: current, changed: !sameCorners(outline, current) };
}

/** What a step of the history holds besides its time: the shape, and how the page names it. */
export interface Shape {
  /** Null for the bare cargo. */
  outline: Outline | null;
  /** The name over the drag number: "Your shape", a designer's name. */
  name: string;
  /** What happened: "moved point 12", "drew a new outline". */
  label: string;
  /** True for a shape of the visitor's own making; only those can be the ghost of the best. */
  own: boolean;
  /** The name the shape gets on the board once it is measured, or null when it gets no row there. */
  entry: string | null;
}

/** One finished move in the history: the shape after it and, once the tunnel has said, its drag. */
export interface Step extends Shape {
  drag: number | null;
  /** Moves with the same key that follow each other within MERGE_MS are one step. */
  key: string | null;
  at: number;
}

/** Nudges of one corner in a row, each within this many milliseconds of the last, are one undo step. */
export const MERGE_MS = 1000;

/**
 * The visitor's moves, oldest first, and where in them the page stands. Undo and redo move `cursor`; a new
 * move after an undo drops the steps that were undone, as every editor does.
 */
export class History {
  readonly steps: Step[] = [];
  cursor = -1;
  // Kept apart from the steps: a new move after an undo drops the undone steps, not the best shape.
  private bestSoFar: { outline: Outline; drag: number } | null = null;

  /** Records a finished move. Returns the step that holds it: a new one, or the one it was merged into. */
  push(shape: Shape, now: number, key: string | null = null): Step {
    const last = this.steps[this.cursor];
    const atEnd = this.cursor === this.steps.length - 1;
    if (key !== null && last && atEnd && last.key === key && now - last.at <= MERGE_MS) {
      last.outline = shape.outline;
      // A slider's steps in a row are one step, named after where the slider stopped.
      last.label = shape.label;
      last.drag = null;
      last.at = now;
      return last;
    }
    this.steps.length = this.cursor + 1;
    const step: Step = { ...shape, drag: null, key, at: now };
    this.steps.push(step);
    this.cursor = this.steps.length - 1;
    return step;
  }

  current(): Step | null {
    return this.steps[this.cursor] ?? null;
  }

  /** Moves to step `index` and returns it, or null when there is no such step. */
  jump(index: number): Step | null {
    if (index < 0 || index >= this.steps.length) return null;
    this.cursor = index;
    return this.steps[index];
  }

  undo(): Step | null {
    return this.jump(this.cursor - 1);
  }

  redo(): Step | null {
    return this.jump(this.cursor + 1);
  }

  /** Writes the drag the tunnel measured for a step. */
  measured(step: Step, drag: number): void {
    step.drag = drag;
    if (step.own && step.outline && (!this.bestSoFar || drag < this.bestSoFar.drag)) {
      this.bestSoFar = { outline: step.outline, drag };
    }
  }

  /** The visitor's own measured shape with the least drag so far, or null before the first one. */
  best(): { outline: Outline; drag: number } | null {
    return this.bestSoFar;
  }
}
