// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { stepLength, type Shape, type Step } from "../edit.ts";
import type { Airfoil, StartKind } from "../shapes.ts";
import type { Outline, Point } from "../tunnel/types.ts";

/** What the panel asks of the page. */
export interface PanelHooks {
  /** Puts a finished move of the visitor's into the tunnel, under the name the step carries. */
  commit(step: Step): void;
  /** Puts a step of the history back into the tunnel, after undo, redo or a click in the list. */
  restore(step: Step): void;
  /** Called whenever undo/redo availability changes so toolbar controls stay in sync. */
  onHistoryChange?(state: { canUndo: boolean; canRedo: boolean }): void;
}

export interface Panel {
  /** Records a shape that came from elsewhere: the pen, a row of the board, a link, the bare cargo. */
  record(shape: Shape): void;
  /** The tunnel has finished measuring `outline`. */
  measured(outline: Outline | null, drag: number): void;
  /** True while a corner moves, or a slider shapes an airfoil, and the tunnel still holds the shape before. */
  previewing(): boolean;
  /** Whether the pointer press is on a handle; if so, the panel takes it and the pen draws nothing. */
  grab(event: PointerEvent): boolean;
  /** Cancels any vertex drag in progress (used when a second touch starts pinch-zoom). */
  cancel(): void;
  /** Shows or hides vertex handles directly on the tunnel canvas (for Move pts mode). */
  setHandlesMode(on: boolean): void;
  /** True when vertex handles are currently visible on the canvas (Design panel open or Move pts mode). */
  handlesVisible(): boolean;
  /** Steps backward / forward through history. */
  undo(): void;
  redo(): void;
  /** Gently smooths the current outline while keeping cargo clearance and symmetry. */
  smooth(): boolean;
  /** The visitor's lowest-drag measured shape so far, if any. */
  best(): { outline: Outline; drag: number } | null;
  /** The ghost of the best shape, the outline, its handles and, while a corner moves, the guides. */
  paint(ctx: CanvasRenderingContext2D): void;
}

/** A corner being moved: where the move started and where the corner is now. */
export interface Move {
  index: number;
  before: Outline;
  outline: Outline;
  pointer: number | null;
  offset: Point;
}

export const INK = "#141619";
export const PICKED = "#b4380b";
export const PAPER = "#faf8f5";
export const REACH = { mouse: 10, pen: 14, touch: 22 } as const;
export const HANDLE = 3.5;
export const HANDLE_PICKED = 5.5;
export const START_CORNERS = 16;
export const PERCENT = 100;

export function format(value: number | null): string {
  return value === null ? "–" : value.toFixed(3);
}

/** "NACA 2430": camber in percent, its place in tenths, thickness in percent. No camber has no place. */
export function nacaName({ thickness, camber, camberAt }: Airfoil): string {
  const m = Math.round(camber * PERCENT), p = Math.round(camberAt * 10);
  return "NACA " + (m === 0 ? "00" : String(m) + p) + String(Math.round(thickness * PERCENT)).padStart(2, "0");
}

function byId<T extends HTMLElement>(id: string, kind: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof kind)) throw new Error(`index.html has no #${id} of the expected kind.`);
  return element;
}

export function queryPanelDom() {
  const details = byId("design", HTMLDetailsElement);
  const pointName = byId("point-name", HTMLElement);
  const fields = {
    x: byId("point-x", HTMLInputElement),
    y: byId("point-y", HTMLInputElement),
    r: byId("point-r", HTMLInputElement),
    t: byId("point-t", HTMLInputElement),
  };
  const mirrorBox = byId("mirror", HTMLInputElement);
  const say = byId("design-say", HTMLElement);
  const guessNumber = byId("design-guess", HTMLElement);
  const dragNumber = byId("design-drag", HTMLElement);
  const settle = byId("settle", HTMLCanvasElement);
  const undoButton = byId("undo", HTMLButtonElement);
  const redoButton = byId("redo", HTMLButtonElement);
  const list = byId("history", HTMLOListElement);
  const pushBox = byId("push", HTMLInputElement);
  const pushKey = byId("push-key", HTMLElement);
  const pushSay = byId("push-say", HTMLElement);
  const starts: Record<StartKind, HTMLButtonElement> = {
    teardrop: byId("start-teardrop", HTMLButtonElement),
    ellipse: byId("start-ellipse", HTMLButtonElement),
    wedge: byId("start-wedge", HTMLButtonElement),
    airfoil: byId("start-airfoil", HTMLButtonElement),
  };
  const sliders: Record<keyof Airfoil, HTMLInputElement> = {
    thickness: byId("foil-thickness", HTMLInputElement),
    camber: byId("foil-camber", HTMLInputElement),
    camberAt: byId("foil-camber-at", HTMLInputElement),
  };
  const sliderValues: Record<keyof Airfoil, HTMLOutputElement> = {
    thickness: byId("foil-thickness-value", HTMLOutputElement),
    camber: byId("foil-camber-value", HTMLOutputElement),
    camberAt: byId("foil-camber-at-value", HTMLOutputElement),
  };
  const settleCtx = settle.getContext("2d");
  if (!settleCtx) throw new Error("The settling plot has no 2D drawing context.");

  byId("step-size", HTMLElement).textContent = "Arrow keys move the picked point by " + stepLength("plain")
    + ", with Shift by " + stepLength("coarse") + ", with Alt by " + stepLength("fine")
    + " cargo diameters. Tab picks the next point. Hold Ctrl (⌘ on a Mac) while dragging to snap to a grid and to"
    + " a circle just outside the cargo.";

  return {
    details,
    pointName,
    fields,
    mirrorBox,
    say,
    guessNumber,
    dragNumber,
    settle,
    settleCtx,
    undoButton,
    redoButton,
    list,
    pushBox,
    pushKey,
    pushSay,
    starts,
    sliders,
    sliderValues,
  };
}

export type PanelDom = ReturnType<typeof queryPanelDom>;
