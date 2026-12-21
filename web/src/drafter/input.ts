// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import {
  clampToBox, fromPolar, insertCorner, moveCorner, moveProblem, nudged, round3, sameCorners, toPolar,
  type StepSize,
} from "../edit.ts";
import { gridStep, SNAP_PIXELS, snapPoint, type Snapped } from "../snap.ts";
import type { Outline, Point, TunnelConfig } from "../tunnel/types.ts";
import type { DrafterDom } from "./dom.ts";
import { hitCorner, hitEdge, toTunnel, viewMetrics, type DrafterCamera } from "./paint.ts";
import { ARROWS, cloneOutline, REACH, tryCapture } from "./types.ts";

export interface DrafterInputState {
  getOutline(): Point[];
  setOutline(next: Point[]): void;
  activeOutline(): Outline;
  lock(): number[] | null;
  getPicked(): number | null;
  setPicked(next: number | null): void;
  getHoveredCorner(): number | null;
  setHoveredCorner(next: number | null): void;
  getHoveredEdge(): number | null;
  setHoveredEdge(next: number | null): void;
  setSnapped(next: Snapped | null): void;
  pushSnapshot(next: Point[]): void;
  doUndo(): void;
  doRedo(): void;
  doDeletePoint(): void;
  queueGuess(): void;
  updateGuessNow(): void;
  syncPoint(all?: boolean): void;
  syncUi(): void;
  paint(): void;
}

export function wireDrafterInput(
  dom: DrafterDom,
  config: TunnelConfig,
  cam: DrafterCamera,
  state: DrafterInputState,
) {
  let drag: { index: number; before: Point[]; pointer: number; offset: Point } | null = null;
  let pan: { pointer: number; startX: number; startY: number; cx: number; cy: number } | null = null;
  const activeTouches = new Map<number, Point>();
  let pinch: {
    dist: number; midX: number; midY: number; zoom: number; baseScale: number; cx: number; cy: number;
  } | null = null;

  function pointerPos(event: PointerEvent): Point {
    const rect = dom.canvas.getBoundingClientRect();
    return [event.clientX - rect.left, event.clientY - rect.top];
  }

  function tryMove(index: number, raw: Point, before: Point[], useSnap: boolean): void {
    const m = viewMetrics(dom.canvas, cam);
    let target: Point = [round3(raw[0]) + 0, round3(raw[1]) + 0];
    state.setSnapped(null);
    if (useSnap) {
      const s = snapPoint(target, gridStep(m.scale), SNAP_PIXELS / m.scale);
      target = s.point;
      if (s.x !== null || s.y !== null || s.circle) state.setSnapped(s);
    }
    const clamped = clampToBox(target, config);
    const candidate = moveCorner(before, index, clamped.point, state.lock());
    const problem = moveProblem(before, candidate);
    if (problem) {
      dom.say.textContent = problem;
      return;
    }
    dom.say.textContent = clamped.held ? "Held at the build box." : "";
    state.setOutline(candidate);
    state.queueGuess();
    state.syncPoint();
    state.paint();
  }

  dom.canvas.addEventListener("pointerdown", event => {
    const [sx, sy] = pointerPos(event);
    const m = viewMetrics(dom.canvas, cam);
    const reach = REACH[event.pointerType as keyof typeof REACH] ?? REACH.mouse;
    dom.canvas.focus({ preventScroll: true });

    if (event.pointerType === "touch") {
      activeTouches.set(event.pointerId, [sx, sy]);
      if (activeTouches.size === 2) {
        if (drag) {
          state.setOutline(drag.before);
          drag = null;
          state.setSnapped(null);
          state.updateGuessNow();
          state.syncPoint(true);
        }
        pan = null;
        const pts = [...activeTouches.values()];
        const dist = Math.max(12, Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]));
        pinch = {
          dist,
          midX: (pts[0][0] + pts[1][0]) / 2,
          midY: (pts[0][1] + pts[1][1]) / 2,
          zoom: cam.zoom,
          baseScale: Math.min(m.width / cam.boxWidth, m.height / cam.boxHeight),
          cx: cam.camX,
          cy: cam.camY,
        };
        state.paint();
        return;
      }
      if (activeTouches.size > 2) return;
    }
    if (drag || pan) return;

    if (event.button === 1 || event.altKey) {
      pan = { pointer: event.pointerId, startX: sx, startY: sy, cx: cam.camX, cy: cam.camY };
      tryCapture(dom.canvas, event.pointerId);
      dom.canvas.style.cursor = "grabbing";
      return;
    }

    const shown = state.activeOutline();
    const outline = state.getOutline();
    const corner = hitCorner(shown, sx, sy, reach, cam, m);
    if (corner !== null) {
      state.setPicked(corner);
      state.setHoveredEdge(null);
      const before = cloneOutline(outline);
      const [tx, ty] = toTunnel(sx, sy, cam, m);
      drag = { index: corner, before, pointer: event.pointerId, offset: [outline[corner][0] - tx, outline[corner][1] - ty] };
      tryCapture(dom.canvas, event.pointerId);
      dom.say.textContent = "";
      state.syncPoint(true);
      state.paint();
      return;
    }

    const edgeReach = event.pointerType === "touch" ? 16 : 10;
    const edge = hitEdge(shown, sx, sy, edgeReach, cam, m);
    if (edge !== null) {
      const result = insertCorner(outline, edge, state.lock(), config.maxVertices);
      if ("error" in result) {
        dom.say.textContent = result.error;
        return;
      }
      state.setPicked(result.picked);
      state.setHoveredEdge(null);
      dom.say.textContent = "Added point. Drag to refine.";
      state.pushSnapshot(result.outline);
      const updated = state.getOutline();
      const before = cloneOutline(updated);
      const [tx, ty] = toTunnel(sx, sy, cam, m);
      const p = result.picked;
      drag = { index: p, before, pointer: event.pointerId, offset: [updated[p][0] - tx, updated[p][1] - ty] };
      tryCapture(dom.canvas, event.pointerId);
      return;
    }

    pan = { pointer: event.pointerId, startX: sx, startY: sy, cx: cam.camX, cy: cam.camY };
    tryCapture(dom.canvas, event.pointerId);
    dom.canvas.style.cursor = "grabbing";
  });

  dom.canvas.addEventListener("pointermove", event => {
    const [sx, sy] = pointerPos(event);
    const m = viewMetrics(dom.canvas, cam);
    if (event.pointerType === "touch" && activeTouches.has(event.pointerId)) {
      activeTouches.set(event.pointerId, [sx, sy]);
      if (pinch && activeTouches.size === 2) {
        const pts = [...activeTouches.values()];
        const dist = Math.max(12, Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]));
        const midX = (pts[0][0] + pts[1][0]) / 2;
        const midY = (pts[0][1] + pts[1][1]) / 2;
        cam.zoom = Math.max(0.85, Math.min(8, pinch.zoom * (dist / pinch.dist)));
        const m2 = viewMetrics(dom.canvas, cam);
        const prevScale = pinch.baseScale * pinch.zoom;
        const anchorX = pinch.cx + (pinch.midX - m.width / 2) / prevScale;
        const anchorY = pinch.cy - (pinch.midY - m.height / 2) / prevScale;
        cam.camX = anchorX - (midX - m2.width / 2) / m2.scale;
        cam.camY = anchorY + (midY - m2.height / 2) / m2.scale;
        state.syncUi();
        state.paint();
        return;
      }
    }
    if (pan && pan.pointer === event.pointerId) {
      cam.camX = pan.cx - (sx - pan.startX) / m.scale;
      cam.camY = pan.cy + (sy - pan.startY) / m.scale;
      state.paint();
      return;
    }
    if (drag && drag.pointer === event.pointerId) {
      const [tx, ty] = toTunnel(sx, sy, cam, m);
      const useSnap = dom.snapBox.checked || event.ctrlKey || event.metaKey;
      tryMove(drag.index, [tx + drag.offset[0], ty + drag.offset[1]], drag.before, useSnap);
      return;
    }
    const shown = state.activeOutline();
    const corner = hitCorner(shown, sx, sy, REACH.mouse, cam, m);
    const edge = corner === null ? hitEdge(shown, sx, sy, 10, cam, m) : null;
    if (corner !== state.getHoveredCorner() || edge !== state.getHoveredEdge()) {
      state.setHoveredCorner(corner);
      state.setHoveredEdge(edge);
      dom.canvas.style.cursor = corner !== null ? "grab" : edge !== null ? "copy" : "default";
      state.paint();
    }
  });

  function releaseCapture(pointerId: number): void {
    if (typeof dom.canvas.hasPointerCapture === "function" && dom.canvas.hasPointerCapture(pointerId)) {
      try { dom.canvas.releasePointerCapture(pointerId); } catch { /* capture already released */ }
    }
  }

  function finishPointer(event: PointerEvent, cancelled: boolean): void {
    if (event.pointerType === "touch") {
      activeTouches.delete(event.pointerId);
      if (pinch && activeTouches.size < 2) {
        pinch = null;
        return;
      }
    }
    if (pan && pan.pointer === event.pointerId) {
      pan = null;
      dom.canvas.style.cursor = "default";
      if (!cancelled) releaseCapture(event.pointerId);
      return;
    }
    if (drag && drag.pointer === event.pointerId) {
      const currentDrag = drag;
      drag = null;
      state.setSnapped(null);
      if (!cancelled) releaseCapture(event.pointerId);
      if (cancelled) {
        state.setOutline(currentDrag.before);
        dom.say.textContent = "";
        state.updateGuessNow();
        state.syncPoint(true);
        state.paint();
        return;
      }
      if (!sameCorners(currentDrag.before, state.getOutline())) state.pushSnapshot(state.getOutline());
      else state.paint();
    }
  }
  dom.canvas.addEventListener("pointerup", event => finishPointer(event, false));
  dom.canvas.addEventListener("pointercancel", event => finishPointer(event, true));
  dom.canvas.addEventListener("lostpointercapture", event => finishPointer(event, true));

  dom.canvas.addEventListener("wheel", event => {
    event.preventDefault();
    const m = viewMetrics(dom.canvas, cam);
    const rect = dom.canvas.getBoundingClientRect();
    const sx = event.clientX - rect.left;
    const sy = event.clientY - rect.top;
    const [wx, wy] = toTunnel(sx, sy, cam, m);
    const factor = event.deltaY < 0 ? 1.18 : 1 / 1.18;
    cam.zoom = Math.max(0.85, Math.min(8, cam.zoom * factor));
    const m2 = viewMetrics(dom.canvas, cam);
    cam.camX = wx - (sx - m2.width / 2) / m2.scale;
    cam.camY = wy + (sy - m2.height / 2) / m2.scale;
    state.syncUi();
    state.paint();
  }, { passive: false });

  dom.dialog.addEventListener("keydown", event => {
    const inField = event.target instanceof HTMLTextAreaElement
      || (event.target instanceof HTMLInputElement && event.target.type !== "checkbox" && event.target.type !== "range");
    if ((event.ctrlKey || event.metaKey) && !inField) {
      const k = event.key.toLowerCase();
      if (k === "z" || k === "y") {
        event.preventDefault();
        if (k === "y" || event.shiftKey) state.doRedo();
        else state.doUndo();
        return;
      }
    }
    if (event.key === "Escape" && drag) {
      event.preventDefault();
      state.setOutline(drag.before);
      drag = null;
      state.setSnapped(null);
      dom.say.textContent = "";
      state.updateGuessNow();
      state.syncPoint(true);
      state.paint();
      return;
    }
    if (inField) return;
    const outline = state.getOutline();
    const picked = state.getPicked();
    if (event.key === "Tab" && event.target === dom.canvas) {
      event.preventDefault();
      const n = outline.length;
      state.setPicked(picked === null ? (event.shiftKey ? n - 1 : 0) : (picked + (event.shiftKey ? n - 1 : 1)) % n);
      state.syncPoint(true);
      state.paint();
      return;
    }
    if ((event.key === "Delete" || event.key === "Backspace") && picked !== null) {
      event.preventDefault();
      state.doDeletePoint();
      return;
    }
    const arrow = ARROWS[event.key];
    if (arrow && picked !== null) {
      event.preventDefault();
      const size: StepSize = event.shiftKey ? "coarse" : event.altKey ? "fine" : "plain";
      const cur = outline[picked];
      const clamped = clampToBox([nudged(cur[0], arrow[0], size), nudged(cur[1], arrow[1], size)], config);
      const candidate = moveCorner(outline, picked, clamped.point, state.lock());
      const problem = moveProblem(outline, candidate);
      if (problem) {
        dom.say.textContent = problem;
        return;
      }
      dom.say.textContent = clamped.held ? "Held at the build box." : "";
      state.pushSnapshot(candidate);
    }
  });

  function typed(field: HTMLInputElement): void {
    const picked = state.getPicked();
    if (picked === null) return;
    const value = Number(field.value);
    if (field.value.trim() === "" || !Number.isFinite(value)) {
      dom.say.textContent = "That is not a number.";
      state.syncPoint(true);
      return;
    }
    const outline = state.getOutline();
    const cur = outline[picked];
    let to: Point;
    if (field === dom.fields.x) to = [round3(value) + 0, cur[1]];
    else if (field === dom.fields.y) to = [cur[0], round3(value) + 0];
    else {
      const { r, theta } = toPolar(cur);
      to = field === dom.fields.r ? fromPolar(Math.max(0, value), theta) : fromPolar(r, value);
    }
    const clamped = clampToBox(to, config);
    const candidate = moveCorner(outline, picked, clamped.point, state.lock());
    const problem = moveProblem(outline, candidate);
    if (problem) {
      dom.say.textContent = problem;
      state.syncPoint(true);
      return;
    }
    dom.say.textContent = clamped.held ? "Held at the build box." : "";
    state.pushSnapshot(candidate);
  }
  for (const field of Object.values(dom.fields)) {
    field.addEventListener("change", () => typed(field));
  }

  return {
    draggingIndex: () => (drag ? drag.index : null),
    resetInteraction: () => { drag = null; pan = null; pinch = null; activeTouches.clear(); },
  };
}
