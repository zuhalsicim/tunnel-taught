// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { CARGO_RADIUS, sameCorners } from "../edit.ts";
import { outwardNormals, shade, type Push } from "../hint.ts";
import { CLEARANCE_RADIUS, gridStep, type Snapped } from "../snap.ts";
import type { Outline, Point, TunnelConfig } from "../tunnel/types.ts";
import {
  BETTER, COLD, HANDLE_PICKED_R, HANDLE_R, INK, PAPER, PICKED, pointToSegmentDistance,
} from "./types.ts";

export interface DrafterCamera {
  readonly boxCenterX: number;
  readonly boxWidth: number;
  readonly boxHeight: number;
  zoom: number;
  camX: number;
  camY: number;
}

export interface DrafterViewport {
  width: number;
  height: number;
  dpr: number;
  scale: number;
}

export function createCamera(config: TunnelConfig): DrafterCamera {
  const boxCenterX = (config.xMin + config.xMax) / 2;
  return {
    boxCenterX,
    boxWidth: config.xMax - config.xMin + 1.4,
    boxHeight: config.yMax * 2 + 1.4,
    zoom: 1,
    camX: boxCenterX,
    camY: 0,
  };
}

export function resetCamera(cam: DrafterCamera): void {
  cam.zoom = 1;
  cam.camX = cam.boxCenterX;
  cam.camY = 0;
}

export function viewMetrics(canvas: HTMLCanvasElement, cam: DrafterCamera): DrafterViewport {
  const rect = canvas.getBoundingClientRect();
  const width = Math.max(300, rect.width || 800);
  const height = Math.max(220, rect.height || 460);
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const targetW = Math.round(width * dpr);
  const targetH = Math.round(height * dpr);
  if (canvas.width !== targetW || canvas.height !== targetH) {
    canvas.width = targetW;
    canvas.height = targetH;
  }
  const baseScale = Math.min(width / cam.boxWidth, height / cam.boxHeight);
  return { width, height, dpr, scale: baseScale * cam.zoom };
}

export function toScreen([x, y]: Point, cam: DrafterCamera, m: DrafterViewport): Point {
  return [m.width / 2 + (x - cam.camX) * m.scale, m.height / 2 - (y - cam.camY) * m.scale];
}

export function toTunnel(sx: number, sy: number, cam: DrafterCamera, m: DrafterViewport): Point {
  return [cam.camX + (sx - m.width / 2) / m.scale, cam.camY - (sy - m.height / 2) / m.scale];
}

export function hitCorner(
  shown: Outline, sx: number, sy: number, reach: number, cam: DrafterCamera, m: DrafterViewport,
): number | null {
  let best: number | null = null, bestDist = reach;
  for (let k = 0; k < shown.length; k++) {
    const [cx, cy] = toScreen(shown[k], cam, m);
    const d = Math.hypot(sx - cx, sy - cy);
    if (d <= bestDist) {
      best = k;
      bestDist = d;
    }
  }
  return best;
}

export function hitEdge(
  shown: Outline, sx: number, sy: number, reach: number, cam: DrafterCamera, m: DrafterViewport,
): number | null {
  let best: number | null = null, bestDist = reach;
  for (let k = 0; k < shown.length; k++) {
    const [ax, ay] = toScreen(shown[k], cam, m);
    const [bx, by] = toScreen(shown[(k + 1) % shown.length], cam, m);
    const d = pointToSegmentDistance(sx, sy, ax, ay, bx, by);
    if (d <= bestDist) {
      best = k;
      bestDist = d;
    }
  }
  return best;
}

export interface PaintDrafterParams {
  ctx: CanvasRenderingContext2D;
  canvas: HTMLCanvasElement;
  config: TunnelConfig;
  cam: DrafterCamera;
  shown: Outline;
  bestGhost: { outline: Outline; drag: number } | null;
  snapped: Snapped | null;
  picked: number | null;
  partner: number | undefined;
  hoveredCorner: number | null;
  hoveredEdge: number | null;
  draggingIndex: number | null;
  hinted: (Push | null | undefined)[] | null;
}

export function paintDrafterCanvas(params: PaintDrafterParams): void {
  const {
    ctx, canvas, config, cam, shown, bestGhost, snapped, picked, partner,
    hoveredCorner, hoveredEdge, draggingIndex, hinted,
  } = params;
  const m = viewMetrics(canvas, cam);
  const { width, height, dpr, scale } = m;
  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, width, height);

  const step = gridStep(scale);
  const [leftX, topY] = toTunnel(0, 0, cam, m);
  const [rightX, bottomY] = toTunnel(width, height, cam, m);
  const xStart = Math.ceil(leftX / step) * step;
  const yStart = Math.ceil(bottomY / step) * step;

  ctx.lineWidth = 1;
  for (let x = xStart; x <= rightX + 1e-9; x += step) {
    const sx = Math.round(toScreen([x, 0], cam, m)[0]) + 0.5;
    const major = Math.abs(x - Math.round(x)) < 1e-6;
    ctx.strokeStyle = snapped?.x !== null && snapped?.x !== undefined && Math.abs(snapped.x - x) < 1e-6
      ? "rgba(180,56,11,0.75)"
      : major ? "rgba(20,22,25,0.14)" : "rgba(20,22,25,0.06)";
    ctx.beginPath();
    ctx.moveTo(sx, 0);
    ctx.lineTo(sx, height);
    ctx.stroke();
    if (major) {
      ctx.fillStyle = "rgba(92,94,98,0.8)";
      ctx.font = "11px ui-monospace, Consolas, monospace";
      ctx.textAlign = "left";
      ctx.textBaseline = "top";
      ctx.fillText(String(Math.round(x)), sx + 3, 6);
    }
  }
  for (let y = yStart; y <= topY + 1e-9; y += step) {
    const sy = Math.round(toScreen([0, y], cam, m)[1]) + 0.5;
    const isAxis = Math.abs(y) < 1e-6;
    const major = Math.abs(y - Math.round(y)) < 1e-6;
    ctx.strokeStyle = snapped?.y !== null && snapped?.y !== undefined && Math.abs(snapped.y - y) < 1e-6
      ? "rgba(180,56,11,0.75)"
      : isAxis ? "rgba(20,22,25,0.28)" : major ? "rgba(20,22,25,0.14)" : "rgba(20,22,25,0.06)";
    ctx.beginPath();
    if (isAxis) ctx.setLineDash([4, 4]);
    ctx.moveTo(0, sy);
    ctx.lineTo(width, sy);
    ctx.stroke();
    ctx.setLineDash([]);
    if (major && !isAxis) {
      ctx.fillStyle = "rgba(92,94,98,0.8)";
      ctx.font = "11px ui-monospace, Consolas, monospace";
      ctx.textAlign = "left";
      ctx.textBaseline = "bottom";
      ctx.fillText(String(Math.round(y)), 6, sy - 2);
    }
  }

  const [bx1, by1] = toScreen([config.xMin, config.yMax], cam, m);
  const [bx2, by2] = toScreen([config.xMax, -config.yMax], cam, m);
  ctx.setLineDash([6, 6]);
  ctx.lineWidth = 1.2;
  ctx.strokeStyle = "rgba(20,22,25,0.45)";
  ctx.strokeRect(bx1, by1, bx2 - bx1, by2 - by1);
  ctx.setLineDash([]);

  ctx.fillStyle = "rgba(20,22,25,0.55)";
  ctx.font = "12px ui-sans-serif, Segoe UI, sans-serif";
  ctx.textAlign = "left";
  ctx.textBaseline = "bottom";
  ctx.fillText("wind →", Math.max(10, bx1 + 4), Math.max(24, by1 - 6));

  const [cx, cy] = toScreen([0, 0], cam, m);
  ctx.beginPath();
  ctx.setLineDash([3, 3]);
  ctx.arc(cx, cy, CLEARANCE_RADIUS * scale, 0, 2 * Math.PI);
  ctx.strokeStyle = snapped?.circle ? "rgba(180,56,11,0.85)" : "rgba(20,22,25,0.24)";
  ctx.lineWidth = snapped?.circle ? 1.5 : 1;
  ctx.stroke();
  ctx.setLineDash([]);

  ctx.beginPath();
  ctx.arc(cx, cy, CARGO_RADIUS * scale, 0, 2 * Math.PI);
  ctx.fillStyle = INK;
  ctx.fill();
  ctx.fillStyle = PAPER;
  ctx.font = `600 ${Math.max(10, Math.min(14, Math.round(scale * 0.24)))}px ui-sans-serif, Segoe UI, sans-serif`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("cargo", cx, cy);

  if (bestGhost && !sameCorners(bestGhost.outline, shown)) {
    ctx.beginPath();
    bestGhost.outline.forEach((pt, idx) => {
      const [sx, sy] = toScreen(pt, cam, m);
      if (idx === 0) ctx.moveTo(sx, sy);
      else ctx.lineTo(sx, sy);
    });
    ctx.closePath();
    ctx.setLineDash([5, 5]);
    ctx.lineWidth = 1.4;
    ctx.strokeStyle = "rgba(31, 111, 84, 0.58)";
    ctx.stroke();
    ctx.setLineDash([]);
    const right = bestGhost.outline.reduce((far, pt) => pt[0] > far[0] ? pt : far);
    const [lx, ly] = toScreen(right, cam, m);
    ctx.fillStyle = BETTER;
    ctx.font = "12px ui-monospace, Consolas, monospace";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(`your best ${bestGhost.drag.toFixed(3)}`, lx + 8, ly);
  }

  ctx.beginPath();
  shown.forEach((pt, idx) => {
    const [sx, sy] = toScreen(pt, cam, m);
    if (idx === 0) ctx.moveTo(sx, sy);
    else ctx.lineTo(sx, sy);
  });
  ctx.closePath();
  ctx.fillStyle = "rgba(20,22,25,0.08)";
  ctx.fill();
  ctx.lineWidth = 2;
  ctx.strokeStyle = INK;
  ctx.stroke();

  if (hoveredEdge !== null && hoveredEdge < shown.length && draggingIndex === null && shown.length < config.maxVertices) {
    const a = shown[hoveredEdge], b = shown[(hoveredEdge + 1) % shown.length];
    const [mx, my] = toScreen([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], cam, m);
    ctx.beginPath();
    ctx.arc(mx, my, 7, 0, 2 * Math.PI);
    ctx.fillStyle = PAPER;
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = COLD;
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(mx - 3.5, my);
    ctx.lineTo(mx + 3.5, my);
    ctx.moveTo(mx, my - 3.5);
    ctx.lineTo(mx, my + 3.5);
    ctx.stroke();
  }

  const sizes = (hinted ?? []).map(v => v ? Math.abs(v.slope) : 0);
  const largest = Math.max(0, ...sizes);
  if (hinted && largest > 0) {
    const strong = [...sizes].sort((a, b) => b - a)[Math.max(0, Math.floor(sizes.length / 4) - 1)] ?? Infinity;
    const normals = outwardNormals(shown);
    ctx.beginPath();
    hinted.forEach((value, idx) => {
      const normal = normals[idx];
      if (!value || value.slope === 0 || Math.abs(value.slope) < strong || !normal) return;
      const way = value.slope < 0 ? 1 : -1;
      if (!(way > 0 ? value.out : value.in)) return;
      const dx = way * normal[0], dy = -way * normal[1];
      const [sx, sy] = toScreen(shown[idx], cam, m);
      const from = HANDLE_R + 3, to = from + 16, head = 5;
      const tx = sx + dx * to, ty = sy + dy * to;
      ctx.moveTo(sx + dx * from, sy + dy * from);
      ctx.lineTo(tx, ty);
      ctx.moveTo(tx - head * (dx - 0.6 * dy), ty - head * (dy + 0.6 * dx));
      ctx.lineTo(tx, ty);
      ctx.lineTo(tx - head * (dx + 0.6 * dy), ty - head * (dy - 0.6 * dx));
    });
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineWidth = 4;
    ctx.strokeStyle = PAPER;
    ctx.stroke();
    ctx.lineWidth = 1.8;
    ctx.strokeStyle = COLD;
    ctx.stroke();
  }

  shown.forEach((pt, idx) => {
    if (idx === picked || idx === partner) return;
    const [sx, sy] = toScreen(pt, cam, m);
    ctx.beginPath();
    ctx.arc(sx, sy, idx === hoveredCorner ? HANDLE_R + 1.5 : HANDLE_R, 0, 2 * Math.PI);
    ctx.fillStyle = hinted && largest > 0 ? shade(sizes[idx] / largest) : PAPER;
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = INK;
    ctx.stroke();
  });

  for (const idx of [partner, picked]) {
    if (idx === undefined || idx === null || idx >= shown.length) continue;
    const [sx, sy] = toScreen(shown[idx], cam, m);
    ctx.beginPath();
    ctx.arc(sx, sy, HANDLE_PICKED_R, 0, 2 * Math.PI);
    ctx.fillStyle = idx === picked ? PICKED : PAPER;
    ctx.fill();
    ctx.lineWidth = 2.2;
    ctx.strokeStyle = PICKED;
    ctx.stroke();
  }

  if (draggingIndex !== null) {
    const pt = shown[draggingIndex];
    const [sx, sy] = toScreen(pt, cam, m);
    const text = `${pt[0].toFixed(3)}, ${pt[1].toFixed(3)}`;
    ctx.font = "600 12px ui-monospace, Consolas, monospace";
    const tw = ctx.measureText(text).width + 12;
    const bx = Math.min(width - tw - 8, Math.max(8, sx + 12));
    const by = Math.max(8, sy - 30);
    ctx.fillStyle = "rgba(20,22,25,0.92)";
    ctx.fillRect(bx, by, tw, 22);
    ctx.fillStyle = PAPER;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(text, bx + 6, by + 11);
  }

  ctx.restore();
}
