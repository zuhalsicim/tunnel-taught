// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { fromPolar, nudged, round3, toPolar, type StepSize } from "../edit.ts";
import { gridStep, SNAP_PIXELS, snapPoint, type Snapped } from "../snap.ts";
import type { Outline, Point } from "../tunnel/types.ts";
import type { Projection } from "../view.ts";
import { REACH, type Move, type PanelDom } from "./dom.ts";

const ARROWS: Record<string, Point> = {
  ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1],
};

export interface PanelInputState {
  isOpen(): boolean;
  density(): number;
  getOutline(): Outline;
  getMove(): Move | null;
  getPicked(): number | null;
  setPicked(next: number | null): void;
  setSnapped(next: Snapped | null): void;
  startMove(index: number, pointer: number | null, offset: Point): void;
  moveTo(to: Point): boolean;
  finishMove(how: string, key: string | null): void;
  cancelMove(): void;
  showPoint(all?: boolean): void;
  undo(): void;
  redo(): void;
}

export function wirePanelInput(
  canvas: HTMLCanvasElement,
  projection: Projection,
  dom: PanelDom,
  state: PanelInputState,
) {
  let lastDrag: { clientX: number; clientY: number } | null = null;

  function pointerAt(event: { clientX: number; clientY: number }): Point {
    const box = canvas.getBoundingClientRect();
    return projection.toTunnel(
      (event.clientX - box.left) * canvas.width / box.width,
      (event.clientY - box.top) * canvas.height / box.height,
    );
  }

  function handleAt(event: PointerEvent): number | null {
    if (!state.isOpen()) return null;
    const box = canvas.getBoundingClientRect();
    const px = (event.clientX - box.left) * canvas.width / box.width;
    const py = (event.clientY - box.top) * canvas.height / box.height;
    const kind = event.pointerType as keyof typeof REACH;
    const reach = (REACH[kind] ?? REACH.mouse) * state.density();
    let best: number | null = null, bestDistance = reach;
    state.getOutline().forEach((corner, index) => {
      const [cx, cy] = projection.toCanvas(corner);
      const distance = Math.hypot(cx - px, cy - py);
      if (distance <= bestDistance) {
        best = index;
        bestDistance = distance;
      }
    });
    return best;
  }

  function finishNudge(): void {
    const move = state.getMove();
    if (move && move.pointer === null) state.finishMove("nudged", "point " + move.index);
  }

  function grab(event: PointerEvent): boolean {
    const move = state.getMove();
    if (move && move.pointer !== null) return true;
    const index = handleAt(event);
    if (index === null) {
      if (state.getPicked() !== null && !move) {
        state.setPicked(null);
        state.showPoint();
      }
      return false;
    }
    finishNudge();
    try { canvas.setPointerCapture(event.pointerId); } catch { /* capture unavailable */ }
    const [x, y] = pointerAt(event), corner = state.getOutline()[index];
    state.startMove(index, event.pointerId, [x - corner[0], y - corner[1]]);
    dom.say.textContent = "";
    state.showPoint();
    return true;
  }

  function dragTo(at: { clientX: number; clientY: number }, snap: boolean): void {
    const move = state.getMove();
    if (!move) return;
    lastDrag = at;
    const [x, y] = pointerAt(at);
    const target: Point = [round3(x - move.offset[0]), round3(y - move.offset[1])];
    if (!snap) {
      state.setSnapped(null);
      state.moveTo(target);
      return;
    }
    const pixels = projection.scale / state.density();
    const result = snapPoint(target, gridStep(pixels), SNAP_PIXELS / pixels);
    state.moveTo(result.point);
    const current = state.getMove();
    if (!current) return;
    const [ax, ay] = current.outline[current.index];
    state.setSnapped({
      ...result,
      x: ax === result.x ? result.x : null,
      y: ay === result.y ? result.y : null,
      circle: result.circle && ax === result.point[0] && ay === result.point[1],
    });
  }

  canvas.addEventListener("pointermove", event => {
    const move = state.getMove();
    if (move && move.pointer === event.pointerId) {
      dragTo(event, event.ctrlKey || event.metaKey);
      return;
    }
    if (!move && event.pointerType === "mouse") canvas.style.cursor = handleAt(event) === null ? "" : "move";
  });

  const snapKey = (event: KeyboardEvent) => {
    const move = state.getMove();
    if ((event.key === "Control" || event.key === "Meta") && move && move.pointer !== null && lastDrag) {
      dragTo(lastDrag, event.ctrlKey || event.metaKey);
    }
  };
  document.addEventListener("keydown", snapKey);
  document.addEventListener("keyup", snapKey);

  canvas.addEventListener("pointerup", event => {
    const move = state.getMove();
    if (move && move.pointer === event.pointerId) {
      if (typeof canvas.hasPointerCapture === "function" && canvas.hasPointerCapture(event.pointerId)) {
        try { canvas.releasePointerCapture(event.pointerId); } catch { /* already ended */ }
      }
      lastDrag = null;
      state.finishMove("dragged", null);
    }
  });
  const abortPointer = (event: PointerEvent) => {
    const move = state.getMove();
    if (move && move.pointer === event.pointerId) {
      lastDrag = null;
      state.cancelMove();
    }
  };
  canvas.addEventListener("pointercancel", abortPointer);
  canvas.addEventListener("lostpointercapture", abortPointer);

  function pick(index: number): void {
    finishNudge();
    state.setPicked(index);
    dom.say.textContent = "";
    state.showPoint();
  }

  canvas.addEventListener("focus", event => {
    if (!state.isOpen() || state.getPicked() !== null || !canvas.matches(":focus-visible")) return;
    const from = event.relatedTarget;
    const fromBelow = from instanceof Node && (canvas.compareDocumentPosition(from) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
    const len = state.getOutline().length;
    pick(fromBelow ? len - 1 : 0);
  });
  canvas.addEventListener("blur", finishNudge);

  canvas.addEventListener("keydown", event => {
    const move = state.getMove();
    if (!state.isOpen() || (move !== null && move.pointer !== null)) return;
    const picked = state.getPicked();
    if (event.key === "Escape") {
      if (!move && picked !== null) {
        state.setPicked(null);
        dom.say.textContent = "";
        state.showPoint();
      }
      return;
    }
    const outline = state.getOutline();
    if (event.key === "Tab") {
      const next = picked === null ? (event.shiftKey ? outline.length - 1 : 0) : picked + (event.shiftKey ? -1 : 1);
      if (next < 0 || next >= outline.length) {
        finishNudge();
        return;
      }
      event.preventDefault();
      pick(next);
      return;
    }
    const arrow = ARROWS[event.key];
    if (!arrow || picked === null) return;
    event.preventDefault();
    const size: StepSize = event.shiftKey ? "coarse" : event.altKey ? "fine" : "plain";
    if (!state.getMove()) state.startMove(picked, null, [0, 0]);
    const corner = state.getMove()!.outline[picked];
    state.moveTo([nudged(corner[0], arrow[0], size), nudged(corner[1], arrow[1], size)]);
  });
  canvas.addEventListener("keyup", event => {
    if (event.key in ARROWS) finishNudge();
  });

  function typed(field: HTMLInputElement): void {
    const picked = state.getPicked();
    if (picked === null) return;
    const move = state.getMove();
    if (move && move.pointer !== null) {
      dom.say.textContent = "Let go of the point first.";
      state.showPoint(true);
      return;
    }
    finishNudge();
    const corner = state.getOutline()[picked];
    const value = Number(field.value);
    if (field.value.trim() === "" || !Number.isFinite(value)) {
      dom.say.textContent = "That is not a number.";
      state.showPoint(true);
      return;
    }
    let to: Point;
    if (field === dom.fields.x) to = [round3(value), corner[1]];
    else if (field === dom.fields.y) to = [corner[0], round3(value)];
    else {
      const { r, theta } = toPolar(corner);
      to = field === dom.fields.r ? fromPolar(Math.max(0, value), theta) : fromPolar(r, value);
    }
    state.startMove(picked, null, [0, 0]);
    state.moveTo(to);
    state.finishMove("set", null);
    state.showPoint(true);
  }
  for (const field of Object.values(dom.fields)) {
    field.addEventListener("change", () => typed(field));
    field.addEventListener("keydown", event => {
      if (event.key === "Escape") {
        dom.say.textContent = "";
        field.blur();
        state.showPoint();
      }
    });
  }

  document.addEventListener("keydown", event => {
    if (!(event.ctrlKey || event.metaKey) || (event.key.toLowerCase() !== "z" && event.key.toLowerCase() !== "y")) return;
    if (event.target instanceof HTMLInputElement && event.target.type !== "checkbox") return;
    event.preventDefault();
    if (event.key.toLowerCase() === "y" || event.shiftKey) state.redo();
    else state.undo();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && state.getMove()) {
      lastDrag = null;
      state.cancelMove();
    }
  });

  return {
    grab,
    clearDrag: () => { lastDrag = null; },
  };
}
