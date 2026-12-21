// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Drawing with the pointer: one stroke is one closed outline, or in mirror mode one side mirrored across y = 0.
import { mirrorHalfStroke } from "./camera.ts";
import { holdsCargo, isSimple } from "./edit.ts";
import type { Point, TunnelConfig } from "./tunnel/types.ts";
import type { Projection } from "./view.ts";

export type ToolMode = "draw" | "mirror" | "move" | "pan";

export interface PenPreview {
  raw: readonly Point[];
  mirrored: readonly Point[] | null;
  valid: boolean;
  mirror: boolean;
}

export interface Pen {
  /** The stroke being drawn right now, or null between strokes. */
  stroke(): readonly Point[] | null;
  /** Live validity and mirror preview while drawing, or null between strokes. */
  preview(): PenPreview | null;
  /** Aborts the stroke in progress (for example when a second finger touches down to pinch-zoom). */
  cancel(): void;
}

export interface PenOptions {
  getMode?: () => ToolMode;
  getZoom?: () => number;
  onShortStroke?: (mode: ToolMode) => void;
  onDrawingChange?: (drawing: boolean) => void;
}

// Base spacing in cargo diameters at 1x zoom; tightens when zoomed in so curves stay smooth.
const BASE_SPACING = 0.04;
// Fewer points than this is a click or slip rather than a closed outline.
const MIN_FREEHAND_POINTS = 8;
const MIN_MIRROR_POINTS = 4;
// Minimum enclosed area in square cargo diameters, so an accidental straight-line swipe is ignored instead of
// closing onto itself as an illegal zero-thickness plate.
const MIN_LOOP_AREA = 1e-3;

function enclosedArea(points: readonly Point[]): number {
  let twice = 0;
  for (let i = 0; i < points.length; i++) {
    const [x1, y1] = points[i];
    const [x2, y2] = points[(i + 1) % points.length];
    twice += x1 * y2 - x2 * y1;
  }
  return 0.5 * Math.abs(twice);
}

/**
 * Lets the visitor draw on the canvas and hands every finished stroke over as a closed outline.
 * `yieldTo` is asked first on every press: when another tool on the canvas takes the press, the pen draws
 * nothing until the next one.
 */
export function attachPen(
  canvas: HTMLCanvasElement,
  projection: Projection,
  config: TunnelConfig,
  onOutline: (outline: Point[], mirrored: boolean) => void,
  yieldTo: (event: PointerEvent) => boolean,
  options: PenOptions = {},
): Pen {
  const getMode = options.getMode ?? (() => "draw");
  const getZoom = options.getZoom ?? (() => 1);
  let stroke: Point[] | null = null;
  let strokeMode: ToolMode = "draw";
  // The pointer that draws the stroke. Another finger on the canvas neither adds to it nor ends it.
  let owner: number | null = null;

  // Where the pointer is in the tunnel, held inside the build box.
  const position = (event: PointerEvent): Point => {
    const box = canvas.getBoundingClientRect();
    const [x, y] = projection.toTunnel(
      (event.clientX - box.left) * canvas.width / box.width,
      (event.clientY - box.top) * canvas.height / box.height,
    );
    return [
      Math.max(config.xMin, Math.min(config.xMax, x)),
      Math.max(-config.yMax, Math.min(config.yMax, y)),
    ];
  };

  const spacing = (): number => BASE_SPACING / Math.min(2.5, Math.max(1, getZoom()));

  const cancel = (): void => {
    if (!stroke) return;
    const prevOwner = owner;
    stroke = null;
    owner = null;
    if (prevOwner !== null && canvas.hasPointerCapture?.(prevOwner)) {
      try {
        canvas.releasePointerCapture(prevOwner);
      } catch {
        // Ignore browsers that already released capture.
      }
    }
    options.onDrawingChange?.(false);
  };

  canvas.addEventListener("pointerdown", event => {
    // Only primary mouse button (or touch/pen) starts a stroke.
    if (event.pointerType === "mouse" && event.button !== 0) return;
    // While a stroke is drawn, a second press is ignored: not drawn, and not handed to another tool.
    if (stroke) return;
    if (yieldTo(event)) return;
    const mode = getMode();
    if (mode !== "draw" && mode !== "mirror") return;
    try {
      canvas.setPointerCapture(event.pointerId);
    } catch {
      // No capture on this device: the stroke still works inside the canvas.
    }
    stroke = [position(event)];
    strokeMode = mode;
    owner = event.pointerId;
    options.onDrawingChange?.(true);
  });

  canvas.addEventListener("pointermove", event => {
    if (!stroke || event.pointerId !== owner) return;
    const p = position(event), q = stroke[stroke.length - 1];
    if (Math.hypot(p[0] - q[0], p[1] - q[1]) > spacing()) stroke.push(p);
  });

  const finish = (event: PointerEvent, cancelled: boolean) => {
    if (!stroke || event.pointerId !== owner) return;
    const points = stroke;
    const mode = strokeMode;
    stroke = null;
    owner = null;
    if (typeof canvas.hasPointerCapture === "function" && canvas.hasPointerCapture(event.pointerId)) {
      try {
        canvas.releasePointerCapture(event.pointerId);
      } catch {
        // Ignore release errors when capture has already ended.
      }
    }
    options.onDrawingChange?.(false);
    if (cancelled) return;
    if (mode === "mirror") {
      if (points.length < MIN_MIRROR_POINTS) {
        options.onShortStroke?.(mode);
        return;
      }
      const mirrored = mirrorHalfStroke(points, config, config.maxVertices);
      if (mirrored && enclosedArea(mirrored) >= MIN_LOOP_AREA) onOutline(mirrored, true);
      else options.onShortStroke?.(mode);
      return;
    }
    if (points.length >= MIN_FREEHAND_POINTS) {
      const outline = resample(points, config.maxVertices);
      if (enclosedArea(outline) >= MIN_LOOP_AREA) onOutline(outline, false);
      else options.onShortStroke?.(mode);
    } else if (points.length >= 2) {
      options.onShortStroke?.(mode);
    }
  };
  canvas.addEventListener("pointerup", event => finish(event, false));
  canvas.addEventListener("pointercancel", event => finish(event, true));
  canvas.addEventListener("lostpointercapture", event => finish(event, true));

  const preview = (): PenPreview | null => {
    if (!stroke || stroke.length < 2) return null;
    if (strokeMode === "mirror") {
      const mirrored = stroke.length >= 2 ? mirrorHalfStroke(stroke, config, config.maxVertices) : null;
      const valid = mirrored !== null && holdsCargo(mirrored) && isSimple(mirrored);
      return { raw: stroke, mirrored, valid, mirror: true };
    }
    const candidate = stroke.length >= MIN_FREEHAND_POINTS ? resample(stroke, Math.min(36, config.maxVertices)) : null;
    const valid = candidate !== null && holdsCargo(candidate) && isSimple(candidate);
    return { raw: stroke, mirrored: null, valid, mirror: false };
  };

  return { stroke: () => stroke, preview, cancel };
}

/**
 * Closes the stroke and places `count` vertices along it at equal distances, so that a fast and
 * a slow hand give the same outline. Coordinates are kept to three decimals.
 */
export function resample(stroke: readonly Point[], count: number): Point[] {
  const path = [...stroke, stroke[0]];
  const travelled = [0];
  for (let a = 1; a < path.length; a++) {
    travelled.push(travelled[a - 1] + Math.hypot(path[a][0] - path[a - 1][0], path[a][1] - path[a - 1][1]));
  }
  const total = travelled[travelled.length - 1];

  const outline: Point[] = [];
  let a = 1;
  for (let m = 0; m < count; m++) {
    const want = total * m / count;
    while (a < path.length - 1 && travelled[a] < want) a++;
    const segment = travelled[a] - travelled[a - 1];
    const w = segment > 0 ? Math.max(0, Math.min(1, (want - travelled[a - 1]) / segment)) : 0;
    outline.push([
      Number((path[a - 1][0] + w * (path[a][0] - path[a - 1][0])).toFixed(3)),
      Number((path[a - 1][1] + w * (path[a][1] - path[a - 1][1])).toFixed(3)),
    ]);
  }
  return outline;
}
