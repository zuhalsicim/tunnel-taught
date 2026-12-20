// Drawing with the pointer: one stroke is one closed outline.
import type { Point, TunnelConfig } from "./tunnel/types.ts";
import type { Projection } from "./view.ts";

export interface Pen {
  /** The stroke being drawn right now, or null between strokes. */
  stroke(): readonly Point[] | null;
}

// The pointer has to move this far, in cargo diameters, before the stroke gets a new point.
const MIN_SPACING = 0.04;
// A stroke with fewer points is a click or a slip, not an outline.
const MIN_POINTS = 8;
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
  onOutline: (outline: Point[]) => void,
  yieldTo: (event: PointerEvent) => boolean,
): Pen {
  let stroke: Point[] | null = null;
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

  canvas.addEventListener("pointerdown", event => {
    // While a stroke is drawn, a second press is ignored: not drawn, and not handed to another tool.
    if (stroke) return;
    if (yieldTo(event)) return;
    try {
      canvas.setPointerCapture(event.pointerId);
    } catch {
      // No capture on this device: the stroke still works inside the canvas.
    }
    stroke = [position(event)];
    owner = event.pointerId;
  });

  canvas.addEventListener("pointermove", event => {
    if (!stroke || event.pointerId !== owner) return;
    const p = position(event), q = stroke[stroke.length - 1];
    if (Math.hypot(p[0] - q[0], p[1] - q[1]) > MIN_SPACING) stroke.push(p);
  });

  const finish = (event: PointerEvent) => {
    if (!stroke || event.pointerId !== owner) return;
    const points = stroke;
    stroke = null;
    owner = null;
    if (typeof canvas.hasPointerCapture === "function" && canvas.hasPointerCapture(event.pointerId)) {
      try {
        canvas.releasePointerCapture(event.pointerId);
      } catch {
        // Ignore release errors when capture has already ended.
      }
    }
    if (points.length >= MIN_POINTS) {
      const outline = resample(points, config.maxVertices);
      if (enclosedArea(outline) >= MIN_LOOP_AREA) onOutline(outline);
    }
  };

  const cancel = (event: PointerEvent) => {
    if (!stroke || event.pointerId !== owner) return;
    stroke = null;
    owner = null;
  };

  canvas.addEventListener("pointerup", finish);
  canvas.addEventListener("pointercancel", cancel);
  canvas.addEventListener("lostpointercapture", cancel);

  return { stroke: () => stroke };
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
