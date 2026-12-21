// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import {
  cargoOutline, clampToBox, History, mirrorPartners, moveCorner, moveProblem,
  sameCorners, smoothOutline, stepLength, toPolar, type Step,
} from "../edit.ts";
import { guess, picture, type Guesser } from "../school.ts";
import type { Snapped } from "../snap.ts";
import type { Outline, Point, Tunnel, TunnelConfig } from "../tunnel/types.ts";
import type { Projection } from "../view.ts";
import { format, queryPanelDom, START_CORNERS, type Move, type Panel, type PanelHooks } from "./dom.ts";
import { createPanelHinter, wireStartingShapes } from "./extras.ts";
import { wirePanelInput } from "./input.ts";
import { paintPanelOverlay, plotSettlingCurve } from "./paint.ts";

export function attachPanel(
  canvas: HTMLCanvasElement,
  projection: Projection,
  config: TunnelConfig,
  tunnel: Tunnel,
  guesser: Guesser | null,
  weights: Float32Array | null,
  hooks: PanelHooks,
): Panel {
  const dom = queryPanelDom();
  const history = new History();

  let outline: Outline = cargoOutline(START_CORNERS);
  let partners: number[] | null = null;
  let picked: number | null = null;
  let mirrorWanted = true;
  let move: Move | null = null;
  let guessed: number | null = null;
  let guessQueued = false;
  let preview: Outline | null = null;
  let snapped: Snapped | null = null;
  let handlesMode = false;

  const open = () => dom.details.open || handlesMode;
  const lock = (): number[] | null => (dom.mirrorBox.checked ? partners : null);
  const density = () => canvas.width / canvas.getBoundingClientRect().width;

  const hinter = createPanelHinter(dom, config, weights, {
    currentOutline: () => outline,
    currentLock: lock,
    isBusy: () => move !== null || preview !== null,
    pickedIndex: () => picked,
    onPointUpdated: () => showPoint(),
  });

  function showStep(step: Step, fresh: boolean): void {
    outline = step.outline ?? cargoOutline(START_CORNERS);
    partners = mirrorPartners(outline);
    if (fresh) mirrorWanted = true;
    dom.mirrorBox.disabled = partners === null;
    dom.mirrorBox.checked = partners !== null && mirrorWanted;
    dom.mirrorBox.title = partners === null ? "This outline is not symmetric about the wind axis." : "";
    if (picked !== null && picked >= outline.length) picked = null;
    guessed = guesser ? guess(guesser, picture(step.outline)) : null;
    showPoint();
    showNumbers();
    showHistory();
  }

  function showPoint(all = false): void {
    const corner = picked === null ? null : (move?.outline ?? outline)[picked];
    for (const field of Object.values(dom.fields)) field.disabled = corner === null;
    if (corner === null) {
      dom.pointName.textContent = "No point picked. Press on a point, or Tab to one.";
      for (const field of Object.values(dom.fields)) field.value = "";
      return;
    }
    const partner = lock()?.[picked!];
    const mirrored = partner === undefined ? "" : partner === picked ? ", on the wind axis" : ", mirrored by point " + (partner + 1);
    const hint = hinter.shownHints()?.[picked!];
    const change = hint ? hint.slope * stepLength("plain") : 0;
    const push = hint
      ? ". The guesser: out by " + stepLength("plain") + " changes the drag by " + (change >= 0 ? "+" : "") + change.toFixed(4)
      : "";
    dom.pointName.textContent = "Point " + (picked! + 1) + " of " + outline.length + mirrored + push;
    const { r, theta } = toPolar(corner);
    const put = (field: HTMLInputElement, value: string) => {
      if (all || document.activeElement !== field) field.value = value;
    };
    put(dom.fields.x, String(corner[0]));
    put(dom.fields.y, String(corner[1]));
    put(dom.fields.r, r.toFixed(3));
    put(dom.fields.t, theta.toFixed(1));
  }

  function showNumbers(): void {
    dom.guessNumber.textContent = format(guessed);
    dom.dragNumber.textContent = move || preview ? "–" : format(history.current()?.drag ?? null);
  }

  function showHistory(): void {
    const focused = [...dom.list.querySelectorAll("button")].findIndex(button => button === document.activeElement);
    const items = history.steps.map((step, index) => {
      const before = index > 0 ? history.steps[index - 1].drag : null;
      const button = document.createElement("button");
      const change = index > 0 ? format(before) + " → " + format(step.drag) : format(step.drag);
      button.textContent = "step " + (index + 1) + ": " + change;
      const what = document.createElement("span");
      what.textContent = step.label;
      button.append(what);
      if (index === history.cursor) button.setAttribute("aria-current", "step");
      button.addEventListener("click", () => {
        const target = history.jump(index);
        if (target) restore(target);
      });
      const item = document.createElement("li");
      item.append(button);
      return item;
    });
    dom.list.replaceChildren(...items);
    if (focused >= 0) {
      dom.list.querySelectorAll("button")[Math.min(focused, items.length - 1)]?.focus({ preventScroll: true });
    }
    const current = dom.list.querySelector<HTMLElement>("[aria-current]")?.parentElement;
    if (current) {
      const top = current.offsetTop - dom.list.offsetTop, bottom = top + current.offsetHeight;
      if (top < dom.list.scrollTop) dom.list.scrollTop = top;
      else if (bottom > dom.list.scrollTop + dom.list.clientHeight) dom.list.scrollTop = bottom - dom.list.clientHeight;
    }
    const canUndo = history.cursor > 0;
    const canRedo = history.cursor < history.steps.length - 1;
    dom.undoButton.disabled = !canUndo;
    dom.redoButton.disabled = !canRedo;
    hooks.onHistoryChange?.({ canUndo, canRedo });
  }

  function restore(step: Step): void {
    cancelMove();
    preview = null;
    dom.say.textContent = "";
    hooks.restore(step);
    showStep(step, false);
  }

  function guessCurrent(): void {
    guessed = guesser ? guess(guesser, picture(history.current()?.outline ?? null)) : null;
  }

  function queueGuess(): void {
    if (!guesser || guessQueued) return;
    guessQueued = true;
    requestAnimationFrame(() => {
      guessQueued = false;
      const shown = move?.outline ?? preview;
      if (shown) {
        guessed = guess(guesser, picture(shown));
        dom.guessNumber.textContent = format(guessed);
      }
    });
  }

  function moveTo(to: Point): boolean {
    if (!move) return false;
    if (!Number.isFinite(to[0]) || !Number.isFinite(to[1])) {
      dom.say.textContent = "That is not a place in the tunnel.";
      return false;
    }
    const { point, held } = clampToBox(to, config);
    const next = moveCorner(move.outline, move.index, point, lock());
    const problem = moveProblem(move.before, next);
    if (problem) {
      dom.say.textContent = problem + " The point stays where it was.";
      return false;
    }
    dom.say.textContent = held ? "Held at the edge of the build box." : "";
    move.outline = next;
    showPoint();
    showNumbers();
    queueGuess();
    return true;
  }

  function startMove(index: number, pointer: number | null, offset: Point): void {
    picked = index;
    move = { index, before: outline, outline, pointer, offset };
    showNumbers();
  }

  function finishMove(how: string, key: string | null): void {
    const done = move;
    move = null;
    snapped = null;
    input.clearDrag();
    if (!done || sameCorners(done.outline, done.before)) {
      guessCurrent();
      showNumbers();
      return;
    }
    const step = history.push(
      { outline: done.outline, name: "Your shape", label: how + " point " + (done.index + 1), own: true, entry: "You" },
      performance.now(),
      key,
    );
    hooks.commit(step);
    showStep(step, false);
  }

  function cancelMove(): void {
    if (!move) return;
    if (move.pointer !== null && canvas.hasPointerCapture(move.pointer)) canvas.releasePointerCapture(move.pointer);
    move = null;
    snapped = null;
    input.clearDrag();
    guessCurrent();
    dom.say.textContent = "Move cancelled.";
    showPoint();
    showNumbers();
  }

  const undo = () => { if (move) cancelMove(); const s = history.undo(); if (s) restore(s); };
  const redo = () => { if (move) cancelMove(); const s = history.redo(); if (s) restore(s); };
  dom.undoButton.addEventListener("click", undo);
  dom.redoButton.addEventListener("click", redo);

  const input = wirePanelInput(canvas, projection, dom, {
    isOpen: open,
    density,
    getOutline: () => outline,
    getMove: () => move,
    getPicked: () => picked,
    setPicked: next => { picked = next; },
    setSnapped: next => { snapped = next; },
    startMove,
    moveTo,
    finishMove,
    cancelMove,
    showPoint,
    undo,
    redo,
  });

  dom.mirrorBox.addEventListener("change", () => {
    mirrorWanted = dom.mirrorBox.checked;
    showPoint();
  });

  function syncOpenState(): void {
    canvas.tabIndex = open() ? 0 : -1;
    if (!open()) {
      cancelMove();
      picked = null;
      showPoint();
    }
  }
  dom.details.addEventListener("toggle", syncOpenState);
  canvas.tabIndex = open() ? 0 : -1;

  wireStartingShapes(dom, {
    onSliderInput: previewOutline => {
      cancelMove();
      picked = null;
      showPoint();
      preview = previewOutline;
      showNumbers();
      queueGuess();
    },
    onCommitStart: (nextOutline, label, mergeKey) => {
      cancelMove();
      preview = null;
      const step = history.push(
        { outline: nextOutline, name: "Your shape", label, own: true, entry: "You" },
        performance.now(),
        mergeKey,
      );
      picked = null;
      dom.say.textContent = "";
      hooks.commit(step);
      showStep(step, true);
    },
  });

  function smooth(): boolean {
    cancelMove();
    preview = null;
    const targetOutline = history.current()?.outline ?? null;
    if (!targetOutline) return false;
    const res = smoothOutline(targetOutline, config, lock(), 0.3);
    if (!res.changed) {
      dom.say.textContent = "Already smooth within the cargo and box rules.";
      return false;
    }
    const step = history.push(
      { outline: res.outline, name: "Your shape", label: "smoothed outline", own: true, entry: "You" },
      performance.now(),
      null,
    );
    picked = null;
    dom.say.textContent = "Smoothed outline.";
    hooks.commit(step);
    showStep(step, false);
    return true;
  }

  function setHandlesMode(on: boolean): void {
    handlesMode = on;
    syncOpenState();
  }

  function paint(ctx: CanvasRenderingContext2D): void {
    plotSettlingCurve(dom.settle, dom.settleCtx, tunnel, move !== null || preview !== null, history.current()?.drag ?? null);
    if (!open()) return;
    hinter.requestHint();
    paintPanelOverlay({
      ctx,
      projection,
      config,
      scale: density(),
      shown: move?.outline ?? preview ?? outline,
      best: history.best(),
      snapped,
      movingPoint: move ? move.outline[move.index] : null,
      hasLock: lock() !== null,
      picked,
      partner: picked === null ? undefined : lock()?.[picked],
      hinted: hinter.shownHints(),
    });
  }

  return {
    record(shape) {
      cancelMove();
      preview = null;
      const step = history.push(shape, performance.now());
      picked = null;
      dom.say.textContent = "";
      showStep(step, true);
    },
    measured(measuredOutline, drag) {
      const step = history.current();
      if (!step || step.outline !== measuredOutline) return;
      history.measured(step, drag);
      showNumbers();
      showHistory();
    },
    previewing: () => preview !== null || (move !== null && !sameCorners(move.outline, move.before)),
    best: () => history.best(),
    grab: input.grab,
    cancel: cancelMove,
    setHandlesMode,
    handlesVisible: open,
    undo,
    redo,
    smooth,
    paint,
  };
}
