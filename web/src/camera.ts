// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Pure geometry and camera helpers for main-stage zoom/pan, mirror-draw symmetry,
// weird/fun experiment presets, and the copy-ready prompt for racing any external LLM.
import { clampToBox, holdsCargo, isSimple, round3 } from "./edit.ts";
import type { Point, TunnelConfig } from "./tunnel/types.ts";

export interface Camera {
  zoom: number;
  tx: number;
  ty: number;
}

export const MIN_ZOOM = 1;
export const MAX_ZOOM = 4.5;
export const FOCUS_ZOOM = 2.2;

export function identityCamera(): Camera {
  return { zoom: 1, tx: 0, ty: 0 };
}

/** Keeps the tunnel plane covering the full viewport with no blank margin. */
export function clampCamera(cam: Camera, vw: number, vh: number): Camera {
  const zoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, Number.isFinite(cam.zoom) ? cam.zoom : 1));
  if (vw <= 0 || vh <= 0 || zoom <= 1 + 1e-6) return { zoom: 1, tx: 0, ty: 0 };
  const minTx = vw - vw * zoom;
  const minTy = vh - vh * zoom;
  const tx = Math.max(minTx, Math.min(0, Number.isFinite(cam.tx) ? cam.tx : 0));
  const ty = Math.max(minTy, Math.min(0, Number.isFinite(cam.ty) ? cam.ty : 0));
  return { zoom, tx, ty };
}

/** Zooms by `factor` while keeping viewport pixel `(ax, ay)` pinned to the same tunnel point. */
export function zoomAt(cam: Camera, factor: number, ax: number, ay: number, vw: number, vh: number): Camera {
  const nextZoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, cam.zoom * factor));
  if (vw <= 0 || vh <= 0) return { zoom: nextZoom, tx: 0, ty: 0 };
  const ux = (ax - cam.tx) / cam.zoom;
  const uy = (ay - cam.ty) / cam.zoom;
  return clampCamera({ zoom: nextZoom, tx: ax - ux * nextZoom, ty: ay - uy * nextZoom }, vw, vh);
}

/** Translates camera by screen pixels `(dx, dy)` inside the viewport bounds. */
export function panBy(cam: Camera, dx: number, dy: number, vw: number, vh: number): Camera {
  return clampCamera({ zoom: cam.zoom, tx: cam.tx + dx, ty: cam.ty + dy }, vw, vh);
}

/** Centers the camera on a tunnel coordinate `(targetX, targetY)` at the given zoom level. */
export function focusOn(
  vw: number,
  vh: number,
  config: TunnelConfig,
  targetX = 0.9,
  targetY = 0,
  zoom = FOCUS_ZOOM,
): Camera {
  if (vw <= 0 || vh <= 0) return { zoom: Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, zoom)), tx: 0, ty: 0 };
  const z = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, zoom));
  const u = (targetX + config.centre) / config.length;
  const v = 0.5 - targetY / config.height;
  return clampCamera({ zoom: z, tx: vw * 0.5 - u * vw * z, ty: vh * 0.5 - v * vh * z }, vw, vh);
}

/** Smoothly scales a camera translation when the stage viewport resizes. */
export function rescaleCamera(cam: Camera, oldW: number, oldH: number, newW: number, newH: number): Camera {
  if (oldW <= 0 || oldH <= 0 || newW <= 0 || newH <= 0) return clampCamera(cam, newW, newH);
  return clampCamera({ zoom: cam.zoom, tx: cam.tx * (newW / oldW), ty: cam.ty * (newH / oldH) }, newW, newH);
}

function resampleOpen(points: readonly Point[], count: number): Point[] {
  if (points.length <= 2 || count <= 2) return points.map(([x, y]): Point => [x, y]);
  const dist = [0];
  for (let i = 1; i < points.length; i++) {
    dist.push(dist[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
  }
  const total = dist[dist.length - 1];
  if (total <= 1e-9) return [];
  const out: Point[] = [];
  let idx = 1;
  for (let k = 0; k < count; k++) {
    const want = total * k / (count - 1);
    while (idx < dist.length - 1 && dist[idx] < want) idx++;
    const seg = dist[idx] - dist[idx - 1];
    const t = seg > 0 ? Math.max(0, Math.min(1, (want - dist[idx - 1]) / seg)) : 0;
    out.push([
      points[idx - 1][0] + t * (points[idx][0] - points[idx - 1][0]),
      points[idx - 1][1] + t * (points[idx][1] - points[idx - 1][1]),
    ]);
  }
  return out;
}

/**
 * Turns a single hand-drawn side curve (top or bottom half) into a closed outline symmetric about y = 0.
 * Orders nose -> top -> tail -> bottom counter-clockwise with exact mirrored pairs (<= maxVertices).
 */
export function mirrorHalfStroke(stroke: readonly Point[], config: TunnelConfig, maxVertices = config.maxVertices): Point[] | null {
  if (stroke.length < 2) return null;
  // Project to the upper half (y >= 0) and gently deduplicate near-identical points.
  const upper: Point[] = [];
  for (const [x, y] of stroke) {
    const cx = Math.max(config.xMin, Math.min(config.xMax, x));
    const cy = Math.max(0, Math.min(config.yMax, Math.abs(y)));
    const prev = upper[upper.length - 1];
    if (!prev || Math.hypot(cx - prev[0], cy - prev[1]) > 0.015) upper.push([cx, cy]);
  }
  if (upper.length < 2) return null;

  // Ensure nose-to-tail order (left to right) so top and mirrored bottom form a clean simple loop.
  if (upper[upper.length - 1][0] < upper[0][0]) upper.reverse();

  // Enforce non-decreasing x along the curve so hand jitter cannot create bow-tie crossings.
  const ordered: [number, number][] = [[upper[0][0], upper[0][1]]];
  for (let i = 1; i < upper.length; i++) {
    const prev = ordered[ordered.length - 1];
    const next = upper[i];
    if (next[0] > prev[0] + 0.01) {
      ordered.push([next[0], next[1]]);
    } else if (i === upper.length - 1) {
      ordered.push([Math.max(prev[0] + 0.01, Math.min(config.xMax, next[0])), next[1]]);
    } else {
      prev[1] = Math.max(prev[1], next[1]);
    }
  }
  if (ordered.length < 2) return null;

  // Anchor the nose and tail cleanly on the wind axis (y = 0) so the mirrored fairing closes seamlessly.
  const first = ordered[0];
  const last = ordered[ordered.length - 1];
  const maxHalf = Math.max(3, Math.floor(maxVertices / 2));
  const interiorLimit = Math.max(1, maxHalf - 2);
  let profile: readonly Point[] = ordered;
  if (profile.length > interiorLimit) profile = resampleOpen(profile, interiorLimit);

  // One light non-shrinking smoothing pass reduces thumb wobble without pulling the curve into the cargo.
  const smoothed = profile.map((p, i): Point => {
    if (i === 0 || i === profile.length - 1) return [p[0], p[1]];
    const a = profile[i - 1], b = profile[i + 1];
    const sx = p[0] * 0.6 + (a[0] + b[0]) * 0.2;
    const rawSy = p[1] * 0.6 + (a[1] + b[1]) * 0.2;
    const sy = Math.hypot(p[0], p[1]) < 1.25 ? Math.max(p[1], rawSy) : rawSy;
    return [sx, sy];
  });

  // Always close ends straight to y = 0, offsetting slightly outward if the user stopped far from the axis.
  const noseX = Math.max(config.xMin, first[1] > 0.12 ? first[0] - Math.min(0.28, first[1] * 0.35) : first[0]);
  const tailX = Math.min(config.xMax, last[1] > 0.12 ? last[0] + Math.min(0.35, last[1] * 0.4) : last[0]);
  const nose: Point = [round3(noseX) + 0, 0];
  const tail: Point = [round3(tailX) + 0, 0];

  const top: Point[] = [];
  for (const [x, y] of smoothed) {
    const px = round3(Math.max(nose[0] + 0.01, Math.min(tail[0] - 0.01, x))) + 0;
    const py = round3(Math.max(0.02, Math.min(config.yMax, y))) + 0;
    const prev = top[top.length - 1];
    if (!prev || Math.hypot(px - prev[0], py - prev[1]) > 0.015) top.push([px, py]);
  }
  if (top.length === 0) return null;

  // Keep total vertex count <= maxVertices (nose + top + tail + bottom = 2 + 2 * top.length).
  const keepTop = Math.min(top.length, Math.max(1, Math.floor((maxVertices - 2) / 2)));
  const finalTop = top.length > keepTop ? resampleOpen(top, keepTop).map(([x, y]): Point => [round3(x) + 0, round3(y) + 0]) : top;

  const outline: Point[] = [
    nose,
    ...finalTop,
    tail,
    ...[...finalTop].reverse().map(([x, y]): Point => [x, round3(0 - y) + 0]),
  ];
  return outline.length >= 4 ? outline : null;
}

export type FunPresetKind = "wall" | "reverse" | "random";

/** Tall flat bluff wall wrapping the cargo: dramatic vortex shedding and high drag inside safe bounds. */
function bluntWall(config: TunnelConfig): Point[] {
  const xFront = Math.max(config.xMin, -0.78);
  const xBack = Math.min(config.xMax, 0.72);
  const halfH = Math.min(config.yMax - 0.55, 1.45);
  return [
    [round3(xFront), round3(halfH)],
    [round3(xBack), round3(halfH)],
    [round3(xBack), round3(-halfH)],
    [round3(xFront), round3(-halfH)],
  ];
}

/** Backwards teardrop: sharp needle straight into the wind, blunt wide rear downwind. */
function reverseDrop(config: TunnelConfig): Point[] {
  const noseX = Math.max(config.xMin, -2.55);
  const cx = 0.0, r = 0.56;
  const touch = Math.acos(r / Math.abs(noseX - cx));
  const arc = 13;
  const back: Point[] = Array.from({ length: arc }, (_, k): Point => {
    const angle = -Math.PI + touch + k * (2 * Math.PI - 2 * touch) / (arc - 1);
    const p = clampToBox([round3(cx + r * Math.cos(angle)), round3(r * Math.sin(angle))], config).point;
    return [p[0] + 0, p[1] + 0];
  });
  const tip: Point = [round3(noseX) + 0, 0];
  const lerp = (a: Point, b: Point, n: number): Point[] => Array.from({ length: n }, (_, k): Point => {
    const t = k / n;
    return [round3(a[0] + t * (b[0] - a[0])) + 0, round3(a[1] + t * (b[1] - a[1])) + 0];
  });
  return [tip, ...lerp(tip, back[0], 4).slice(1), ...back, ...lerp(back[arc - 1], tip, 4).slice(1)];
}

/** Generates a random valid symmetric fairing around the cargo to spark exploration. */
function randomFairing(config: TunnelConfig, rng: () => number): Point[] {
  const noseX = -(0.62 + rng() * 1.65);
  const tailX = 0.85 + rng() * 3.1;
  const peakY = 0.58 + rng() * 0.62;
  const peakFrac = 0.16 + rng() * 0.36;
  const bulge = 0.72 + rng() * 0.48;
  const tailPinch = 0.12 + rng() * 0.55;
  const stations = 9;
  const top: Point[] = [];
  for (let i = 1; i <= stations; i++) {
    const t = i / (stations + 1);
    const x = noseX + (tailX - noseX) * t;
    let y: number;
    if (t <= peakFrac) {
      const u = t / peakFrac;
      y = peakY * Math.pow(Math.sin(u * Math.PI * 0.5), 0.72);
    } else {
      const u = (t - peakFrac) / (1 - peakFrac);
      y = peakY * Math.pow(Math.max(0, 1 - u), tailPinch) * (1 + (bulge - 1) * Math.sin(u * Math.PI) * 0.45);
    }
    // Guarantee the fairing clears the round cargo (radius 0.5) plus a snug margin.
    if (Math.abs(x) < 0.58) {
      const minClear = Math.sqrt(Math.max(0, 0.55 * 0.55 - x * x)) + 0.04;
      y = Math.max(y, minClear);
    }
    top.push([round3(Math.max(config.xMin + 0.02, Math.min(config.xMax - 0.02, x))) + 0, round3(Math.max(0.03, Math.min(config.yMax - 0.05, y))) + 0]);
  }
  const nose: Point = [round3(Math.max(config.xMin, noseX)) + 0, 0];
  const tail: Point = [round3(Math.min(config.xMax, tailX)) + 0, 0];
  const outline: Point[] = [nose, ...top, tail, ...[...top].reverse().map(([x, y]): Point => [x, round3(0 - y) + 0])];
  if (holdsCargo(outline) && isSimple(outline)) return outline;
  // Safe fallback if an extreme edge draw clipped cargo clearance.
  return randomFairingFallback(config, noseX, tailX, peakY);
}

function randomFairingFallback(config: TunnelConfig, noseX: number, tailX: number, peakY: number): Point[] {
  const nX = round3(Math.max(config.xMin, Math.min(-0.62, noseX)));
  const tX = round3(Math.min(config.xMax, Math.max(0.9, tailX)));
  const h = round3(Math.min(config.yMax - 0.1, Math.max(0.62, peakY)));
  return [
    [nX, 0],
    [-0.55, h * 0.92],
    [0, h],
    [0.55, h * 0.9],
    [tX, 0],
    [0.55, -h * 0.9],
    [0, -h],
    [-0.55, -h * 0.92],
  ];
}

export function funPreset(kind: FunPresetKind, config: TunnelConfig, rng: () => number = Math.random): Point[] {
  if (kind === "wall") return bluntWall(config);
  if (kind === "reverse") return reverseDrop(config);
  return randomFairing(config, rng);
}

/** Paste-ready prompt so visitors can challenge ChatGPT, Claude, Gemini, or any local LLM and paste the shape back. */
export function buildLlmChallengePrompt(config: TunnelConfig): string {
  return [
    "Design a single closed 2D aerodynamic fairing around a circular cargo inside a 2D wind tunnel (Re = 100, wind flows left to right along +x).",
    "",
    "Rules:",
    `- Output ONLY a JSON array of [x, y] coordinate pairs: [[x1, y1], [x2, y2], ...] (between 12 and ${config.maxVertices} points, no markdown prose inside the array).`,
    `- Build box: ${config.xMin} <= x <= ${config.xMax} and ${-config.yMax} <= y <= ${config.yMax}.`,
    "- Cargo circle centered at (0, 0) with radius 0.50: every edge of your polygon must stay strictly outside it.",
    "- Simple closed polygon with no self-intersections. Do not repeat the first point at the end.",
    "- Goal: minimize total drag (pressure drag + skin friction drag). Bare cargo scores 1.551 here (1.509 official). Trained LFM3-1.7B scores 1.117 here (1.103 official).",
    "",
    "Return only the JSON array so I can paste it straight into https://zuhalsicimkaradavut.com/tunnel-taught/ (Outline editor -> Paste).",
  ].join("\n");
}
