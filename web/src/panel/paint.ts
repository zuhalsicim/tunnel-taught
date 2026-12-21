// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { sameCorners } from "../edit.ts";
import { outwardNormals, shade, type Push } from "../hint.ts";
import { CLEARANCE_RADIUS, gridStep, type Snapped } from "../snap.ts";
import type { Outline, Point, Tunnel, TunnelConfig } from "../tunnel/types.ts";
import type { Projection } from "../view.ts";
import { HANDLE, HANDLE_PICKED, INK, PAPER, PICKED } from "./dom.ts";

export function plotSettlingCurve(
  settle: HTMLCanvasElement,
  settleCtx: CanvasRenderingContext2D,
  tunnel: Tunnel,
  previewActive: boolean,
  currentDrag: number | null,
): void {
  const { width, height } = settle;
  settleCtx.clearRect(0, 0, width, height);
  const have = Math.floor(tunnel.time() / tunnel.stepsPerSample);
  const total = Math.floor(tunnel.steps / tunnel.stepsPerSample);
  if (previewActive || have < 2) return;
  const from = Math.floor(total / 10), half = Math.floor(total / 2);
  const perColumn = (total - from) / width;
  const span = Math.max(1, Math.round(total / 40));
  const recent: number[] = [], settled: (number | null)[] = [];
  let sinceHalf = 0, counted = 0, next = half;
  for (let column = 0; column < width; column++) {
    const end = Math.min(have, from + Math.floor((column + 1) * perColumn));
    if (end <= from + Math.floor(column * perColumn)) break;
    const start = Math.max(0, end - span);
    let sum = 0;
    for (let i = start; i < end; i++) sum += tunnel.dragSamples[i];
    for (; next < end; next++, counted++) sinceHalf += tunnel.dragSamples[next];
    if (!Number.isFinite(sum) || !Number.isFinite(sinceHalf)) return;
    recent.push(sum / (end - start));
    settled.push(counted >= span ? sinceHalf / counted : null);
  }
  if (recent.length < 2) return;
  const drawn = [...recent, ...settled.filter((value): value is number => value !== null)];
  if (currentDrag !== null) drawn.push(currentDrag);
  let low = Math.min(...drawn), high = Math.max(...drawn);
  const pad = Math.max(0.02, 0.1 * (high - low));
  low -= pad;
  high += pad;
  const yOf = (v: number) => height - (v - low) / (high - low) * height;
  settleCtx.fillStyle = "rgba(23,24,26,0.06)";
  settleCtx.fillRect((half - from) / perColumn, 0, width, height);
  const line = (values: (number | null)[], style: string, lineWidth: number) => {
    settleCtx.beginPath();
    let drawing = false;
    values.forEach((value, column) => {
      if (value === null) return;
      if (drawing) settleCtx.lineTo(column + 0.5, yOf(value));
      else settleCtx.moveTo(column + 0.5, yOf(value));
      drawing = true;
    });
    settleCtx.lineWidth = lineWidth;
    settleCtx.strokeStyle = style;
    settleCtx.stroke();
  };
  line(recent, "rgba(23,24,26,0.3)", 1.5);
  line(settled, INK, 3);
  if (currentDrag !== null) {
    settleCtx.setLineDash([6, 5]);
    settleCtx.strokeStyle = PICKED;
    settleCtx.beginPath();
    settleCtx.moveTo(0, yOf(currentDrag));
    settleCtx.lineTo(width, yOf(currentDrag));
    settleCtx.stroke();
    settleCtx.setLineDash([]);
  }
}

function trace(ctx: CanvasRenderingContext2D, projection: Projection, corners: Outline): void {
  ctx.beginPath();
  corners.forEach((corner, index) => {
    const [x, y] = projection.toCanvas(corner);
    if (index) ctx.lineTo(x, y);
    else ctx.moveTo(x, y);
  });
  ctx.closePath();
}

function paintSnap(
  ctx: CanvasRenderingContext2D,
  projection: Projection,
  config: TunnelConfig,
  snapped: Snapped | null,
  scale: number,
): void {
  if (!snapped) return;
  const step = gridStep(projection.scale / scale);
  const [left, top] = projection.toCanvas([config.xMin, config.yMax]);
  const [right, bottom] = projection.toCanvas([config.xMax, -config.yMax]);
  const faint = "rgba(23,24,26,0.12)", strong = "rgba(180,56,11,0.75)";
  ctx.lineWidth = scale;
  for (let x = Math.ceil(config.xMin / step) * step; x <= config.xMax + 1e-9; x += step) {
    const [cx] = projection.toCanvas([x, 0]);
    ctx.strokeStyle = snapped.x !== null && Math.abs(snapped.x - x) < 1e-9 ? strong : faint;
    ctx.beginPath();
    ctx.moveTo(cx, top);
    ctx.lineTo(cx, bottom);
    ctx.stroke();
  }
  for (let y = Math.ceil(-config.yMax / step) * step; y <= config.yMax + 1e-9; y += step) {
    const [, cy] = projection.toCanvas([0, y]);
    ctx.strokeStyle = snapped.y !== null && Math.abs(snapped.y - y) < 1e-9 ? strong : faint;
    ctx.beginPath();
    ctx.moveTo(left, cy);
    ctx.lineTo(right, cy);
    ctx.stroke();
  }
  const [cx, cy] = projection.toCanvas([0, 0]);
  ctx.setLineDash([3 * scale, 3 * scale]);
  ctx.strokeStyle = snapped.circle ? strong : "rgba(23,24,26,0.35)";
  ctx.beginPath();
  ctx.arc(cx, cy, CLEARANCE_RADIUS * projection.scale, 0, 2 * Math.PI);
  ctx.stroke();
  ctx.setLineDash([]);
}

function paintArrows(
  ctx: CanvasRenderingContext2D,
  projection: Projection,
  shown: Outline,
  hinted: (Push | null | undefined)[],
  strong: number,
  scale: number,
): void {
  const normals = outwardNormals(shown);
  ctx.beginPath();
  hinted.forEach((value, index) => {
    const normal = normals[index];
    if (!value || value.slope === 0 || Math.abs(value.slope) < strong || !normal) return;
    const way = value.slope < 0 ? 1 : -1;
    if (!(way > 0 ? value.out : value.in)) return;
    const dx = way * normal[0], dy = -way * normal[1];
    const [x, y] = projection.toCanvas(shown[index]);
    const from = (HANDLE + 2) * scale, to = from + 12 * scale, head = 4 * scale;
    const tipX = x + dx * to, tipY = y + dy * to;
    ctx.moveTo(x + dx * from, y + dy * from);
    ctx.lineTo(tipX, tipY);
    ctx.moveTo(tipX - head * (dx - 0.6 * dy), tipY - head * (dy + 0.6 * dx));
    ctx.lineTo(tipX, tipY);
    ctx.lineTo(tipX - head * (dx + 0.6 * dy), tipY - head * (dy - 0.6 * dx));
  });
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.lineWidth = 4 * scale;
  ctx.strokeStyle = PAPER;
  ctx.stroke();
  ctx.lineWidth = 1.5 * scale;
  ctx.strokeStyle = INK;
  ctx.stroke();
  ctx.lineCap = "butt";
  ctx.lineJoin = "miter";
}

export interface PaintPanelParams {
  ctx: CanvasRenderingContext2D;
  projection: Projection;
  config: TunnelConfig;
  scale: number;
  shown: Outline;
  best: { outline: Outline; drag: number } | null;
  snapped: Snapped | null;
  movingPoint: Point | null;
  hasLock: boolean;
  picked: number | null;
  partner: number | undefined;
  hinted: (Push | null | undefined)[] | null;
}

export function paintPanelOverlay(params: PaintPanelParams): void {
  const {
    ctx, projection, config, scale, shown, best, snapped, movingPoint, hasLock, picked, partner, hinted,
  } = params;

  if (best && !sameCorners(best.outline, shown)) {
    trace(ctx, projection, best.outline);
    ctx.setLineDash([4 * scale, 4 * scale]);
    ctx.lineWidth = 1.2 * scale;
    ctx.strokeStyle = "rgba(23,24,26,0.38)";
    ctx.stroke();
    ctx.setLineDash([]);
    const right = best.outline.reduce((far, corner) => corner[0] > far[0] ? corner : far);
    const [lx, ly] = projection.toCanvas(right);
    ctx.fillStyle = "rgba(23,24,26,0.6)";
    ctx.font = `${Math.round(11 * scale)}px ui-sans-serif, Segoe UI, sans-serif`;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText("your best " + best.drag.toFixed(3), lx + 6 * scale, ly);
  }

  paintSnap(ctx, projection, config, snapped, scale);
  if (movingPoint) {
    const [ax, ay] = projection.toCanvas([config.xMin, 0]);
    const [bx] = projection.toCanvas([config.xMax, 0]);
    const [cx, cy] = projection.toCanvas([0, 0]);
    const [px, py] = projection.toCanvas(movingPoint);
    ctx.setLineDash([2 * scale, 4 * scale]);
    ctx.lineWidth = scale;
    ctx.strokeStyle = "rgba(23,24,26,0.45)";
    ctx.beginPath();
    if (hasLock) {
      ctx.moveTo(ax, ay);
      ctx.lineTo(bx, ay);
    }
    ctx.moveTo(cx, cy);
    ctx.lineTo(px, py);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  trace(ctx, projection, shown);
  ctx.lineWidth = 1.5 * scale;
  ctx.strokeStyle = INK;
  ctx.stroke();

  const sizes = (hinted ?? []).map(value => value ? Math.abs(value.slope) : 0);
  const largest = Math.max(0, ...sizes);
  const strong = [...sizes].sort((a, b) => b - a)[Math.max(0, Math.floor(sizes.length / 4) - 1)] ?? Infinity;
  if (hinted && largest > 0) paintArrows(ctx, projection, shown, hinted, strong, scale);
  shown.forEach((corner, index) => {
    if (index === picked || index === partner) return;
    const [x, y] = projection.toCanvas(corner);
    ctx.beginPath();
    ctx.arc(x, y, HANDLE * scale, 0, 2 * Math.PI);
    ctx.fillStyle = hinted && largest > 0 ? shade(sizes[index] / largest) : PAPER;
    ctx.fill();
    ctx.lineWidth = 1.2 * scale;
    ctx.strokeStyle = INK;
    ctx.stroke();
  });
  for (const index of [partner, picked]) {
    if (index === undefined || index === null) continue;
    const [x, y] = projection.toCanvas(shown[index]);
    ctx.beginPath();
    ctx.arc(x, y, HANDLE_PICKED * scale, 0, 2 * Math.PI);
    ctx.fillStyle = index === picked ? PICKED : PAPER;
    ctx.fill();
    ctx.lineWidth = 2 * scale;
    ctx.strokeStyle = PICKED;
    ctx.stroke();
  }
}
