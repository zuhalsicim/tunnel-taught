// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// What goes on the 2D canvas: the flow picture of the processor back end, and the markings that
// lie on top of the flow whichever back end computes it.
import type { PenPreview } from "./draw.ts";
import type { CpuTunnel } from "./tunnel/cpu.ts";
import type { Field } from "./tunnel/probe.ts";
import type { Outline, Point, TunnelConfig } from "./tunnel/types.ts";

// The same colours as --paper, --you and --better in style.css.
const PAPER = "#faf8f5", ACCENT = "#b4380b", VALID = "#1d6b45";

export interface Projection {
  /** Canvas pixels per cargo diameter. */
  readonly scale: number;
  toCanvas(point: Point): Point;
  toTunnel(x: number, y: number): Point;
}

export interface OverlayOptions {
  /** Canvas pixels per CSS pixel so dashes, outlines, and text stay crisp at any zoom level. */
  uiScale?: number;
  /** Live drawing preview (including mirror reflection and cargo-wrap validity). */
  preview?: PenPreview | null;
  /** Dashed horizontal centerline shown while Mirror draw mode is active. */
  mirrorAxis?: boolean;
  /** Faint ghost outline of the visitor's best measured fairing when Design panel handles are hidden. */
  best?: { outline: Outline; drag: number } | null;
}

export function makeProjection(canvas: HTMLCanvasElement, config: TunnelConfig): Projection {
  const scale = canvas.width / config.length;
  return {
    scale,
    toCanvas: ([x, y]) => [(x + config.centre) * scale, canvas.height - (y + config.height / 2) * scale],
    toTunnel: (x, y) => [x / scale - config.centre, (canvas.height - y) / scale - config.height / 2],
  };
}

export function context2d(canvas: HTMLCanvasElement): CanvasRenderingContext2D {
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("This canvas has no 2D drawing context.");
  return ctx;
}

/**
 * Returns a function that paints the flow of the processor back end: one pixel per cell on a
 * small canvas, which is then stretched smoothly over the visible one.
 */
export function makeCpuFlowPainter(
  tunnel: CpuTunnel,
  ctx: CanvasRenderingContext2D,
  config: TunnelConfig,
): (field: Field) => void {
  const { nx, ny } = tunnel;
  const U = config.u, n = config.n;
  const small = document.createElement("canvas");
  small.width = nx;
  small.height = ny;
  const smallCtx = context2d(small);
  const image = smallCtx.createImageData(nx, ny);
  const ux = new Float64Array(nx * ny), uy = new Float64Array(nx * ny), cp = new Float64Array(nx * ny);
  // A colour between the paper and the warm or the cold end, for a value from -1 to 1. Below 0.06 a swirl
  // is start-up ripple, below 0.03 a pressure is too small to matter: both are left blank.
  const tint = (value: number, floor: number): [number, number, number] => {
    const w = Math.max(-1, Math.min(1, value));
    const a = Math.pow(Math.max(0, (Math.abs(w) - floor) / (1 - floor)), 0.7);
    return w > 0
      ? [250 - 70 * a, 248 - 192 * a, 245 - 234 * a]   // warm: turning one way, or pressure above the tunnel's edge
      : [250 - 219 * a, 248 - 170 * a, 245 - 89 * a];   // cold: the other way, or below it
  };

  return field => {
    tunnel.velocity(ux, uy);
    if (field === "pressure") tunnel.pressure(cp);
    const pixels = image.data;
    for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
      const k = i * ny + j, p = 4 * ((ny - 1 - j) * nx + i);   // image rows run downwards, the tunnel's y runs up
      let r: number, g: number, b: number;
      if (tunnel.solid[k]) {
        r = 20; g = 22; b = 25;
      } else if (field === "speed") {
        const s = Math.min(1.6, Math.hypot(ux[k], uy[k]) / U) / 1.6;   // 0 still, 1 fast
        r = 250 - 215 * s; g = 248 - 170 * s; b = 245 - 90 * s;
      } else if (field === "pressure") {
        [r, g, b] = tint(cp[k], 0.03);
      } else {
        // Swirl of the fluid from the neighbours' velocities: one-sided at the inlet and outlet, wrapped at top and bottom.
        const ip = i < nx - 1 ? k + ny : k, im = i > 0 ? k - ny : k;
        const jp = j < ny - 1 ? k + 1 : k - j, jm = j > 0 ? k - 1 : k + ny - 1 - j;
        let w = ((uy[ip] - uy[im]) / ((ip - im) / ny || 1) - (ux[jp] - ux[jm]) / 2) * n / U / 3;
        if (i < 2 || i > nx - 3) w = 0;   // the inlet and outlet columns are boundary values, not flow
        [r, g, b] = tint(w, 0.06);
      }
      pixels[p] = r; pixels[p + 1] = g; pixels[p + 2] = b; pixels[p + 3] = 255;
    }
    smallCtx.putImageData(image, 0, 0);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(small, 0, 0, ctx.canvas.width, ctx.canvas.height);
  };
}

/** The markings on top of the flow: build box, cargo, wind direction, optional best ghost, and the live stroke preview. */
export function paintOverlay(
  ctx: CanvasRenderingContext2D,
  projection: Projection,
  config: TunnelConfig,
  stroke: readonly Point[] | null,
  options: OverlayOptions = {},
): void {
  const s = options.uiScale && Number.isFinite(options.uiScale) ? Math.max(0.3, Math.min(3, options.uiScale)) : 1;
  const [left, top] = projection.toCanvas([config.xMin, config.yMax]);
  const [right, bottom] = projection.toCanvas([config.xMax, -config.yMax]);
  ctx.setLineDash([5 * s, 6 * s]);
  ctx.lineWidth = s;
  ctx.strokeStyle = "rgba(23,24,26,0.45)";
  ctx.strokeRect(left, top, right - left, bottom - top);
  ctx.setLineDash([]);

  if (options.mirrorAxis) {
    const [ax, ay] = projection.toCanvas([config.xMin, 0]);
    const [bx] = projection.toCanvas([config.xMax, 0]);
    ctx.setLineDash([6 * s, 5 * s]);
    ctx.lineWidth = 1.2 * s;
    ctx.strokeStyle = "rgba(29,107,69,0.55)";
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, ay);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "rgba(29,107,69,0.82)";
    ctx.font = `600 ${Math.round(11 * s)}px ui-sans-serif, Segoe UI, sans-serif`;
    ctx.textAlign = "right";
    ctx.textBaseline = "bottom";
    ctx.fillText("mirror axis (draw one side)", bx - 6 * s, ay - 5 * s);
  }

  if (options.best) {
    ctx.beginPath();
    options.best.outline.forEach((pt, idx) => {
      const [px, py] = projection.toCanvas(pt);
      if (idx) ctx.lineTo(px, py);
      else ctx.moveTo(px, py);
    });
    ctx.closePath();
    ctx.setLineDash([4 * s, 4 * s]);
    ctx.lineWidth = 1.25 * s;
    ctx.strokeStyle = "rgba(29,107,69,0.55)";
    ctx.stroke();
    ctx.setLineDash([]);
    const rightPt = options.best.outline.reduce((far, corner) => corner[0] > far[0] ? corner : far);
    const [lx, ly] = projection.toCanvas(rightPt);
    ctx.fillStyle = "rgba(29,107,69,0.85)";
    ctx.font = `600 ${Math.round(11 * s)}px ui-sans-serif, Segoe UI, sans-serif`;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText("best " + options.best.drag.toFixed(3), lx + 6 * s, ly);
  }

  const [cx, cy] = projection.toCanvas([0, 0]);
  const cargoR = Math.max(4, projection.scale / 2 - 2 * s);
  ctx.beginPath();
  ctx.arc(cx, cy, cargoR, 0, 2 * Math.PI);
  ctx.lineWidth = 2 * s;
  ctx.strokeStyle = PAPER;
  ctx.stroke();
  if (cargoR >= 12) {
    ctx.fillStyle = PAPER;
    const cargoFont = Math.max(8, Math.min(Math.round(12 * s), Math.round(cargoR * 0.62)));
    ctx.font = `600 ${cargoFont}px ui-sans-serif, Segoe UI, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("cargo", cx, cy);
  }

  ctx.fillStyle = "rgba(23,24,26,0.6)";
  ctx.font = `600 ${Math.round(12 * s)}px ui-sans-serif, Segoe UI, sans-serif`;
  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.fillText("wind →", left + 6 * s, top + 6 * s);

  const preview = options.preview;
  if (preview?.mirrored && preview.mirrored.length >= 3) {
    ctx.beginPath();
    preview.mirrored.forEach((pt, index) => {
      const [x, y] = projection.toCanvas(pt);
      if (index) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
    });
    ctx.closePath();
    ctx.fillStyle = preview.valid ? "rgba(29,107,69,0.14)" : "rgba(180,56,11,0.12)";
    ctx.fill();
    ctx.setLineDash(preview.valid ? [] : [5 * s, 4 * s]);
    ctx.lineWidth = 2.2 * s;
    ctx.strokeStyle = preview.valid ? VALID : ACCENT;
    ctx.stroke();
    ctx.setLineDash([]);
  }

  const activeStroke = preview?.raw ?? stroke;
  if (activeStroke && activeStroke.length > 1) {
    ctx.beginPath();
    activeStroke.forEach((point, index) => {
      const [x, y] = projection.toCanvas(point);
      if (index) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
    });
    ctx.setLineDash(!preview || preview.valid ? [] : [5 * s, 4 * s]);
    ctx.lineWidth = 2.6 * s;
    ctx.strokeStyle = preview?.valid ? VALID : ACCENT;
    ctx.stroke();
    ctx.setLineDash([]);
  }
}
