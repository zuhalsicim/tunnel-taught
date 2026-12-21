// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import {
  cargoOutline, insertCorner, mirrorPartners, removeCorner, smoothOutline, stepLength, toPolar,
} from "../edit.ts";
import type { Push } from "../hint.ts";
import type { HintAnswer, HintRequest } from "../hint.worker.ts";
import { guess, picture, type Guesser } from "../school.ts";
import { AIRFOIL_RANGE, startShape, type Airfoil, type StartKind } from "../shapes.ts";
import type { Snapped } from "../snap.ts";
import type { Outline, Point, TunnelConfig } from "../tunnel/types.ts";
import { queryDrafterDom } from "./dom.ts";
import { wireDrafterInput } from "./input.ts";
import { wireDrafterIo } from "./io.ts";
import { createCamera, paintDrafterCanvas, resetCamera } from "./paint.ts";
import {
  cloneOutline, computeGaugeView, nacaName, PERCENT, START_CORNERS,
  type Drafter, type DrafterHooks, type DrafterTargets,
} from "./types.ts";

export function attachDrafter(
  config: TunnelConfig,
  guesser: Guesser | null,
  weights: Float32Array | null,
  targets: DrafterTargets,
  hooks: DrafterHooks,
): Drafter {
  const dom = queryDrafterDom();
  const cam = createCamera(config);

  let openingOutline: Point[] = cargoOutline(START_CORNERS);
  let openingName: string | null = null;
  let designName: string | null = null;
  let bestGhost: { outline: Outline; drag: number } | null = null;
  let stack: { outline: Point[]; name: string | null }[] = [{ outline: cloneOutline(openingOutline), name: null }];
  let cursor = 0;
  let outline: Point[] = cloneOutline(openingOutline);
  let partners: number[] | null = mirrorPartners(outline);
  let mirrorWanted = true;
  let picked: number | null = null;
  let hoveredCorner: number | null = null;
  let hoveredEdge: number | null = null;
  let snapped: Snapped | null = null;
  let foilPreview: Point[] | null = null;
  let guessed: number | null = null;
  let guessQueued = false;
  let worker: Worker | null = null;
  let hintJob = 0;
  let hintFor: { outline: Outline; partners: number[] | null } | null = null;
  let hints: (Push | null | undefined)[] = [];

  const lock = (): number[] | null => (dom.mirrorBox.checked ? partners : null);
  const activeOutline = (): Outline => foilPreview ?? outline;

  function syncSymmetry(fresh: boolean): void {
    partners = mirrorPartners(outline);
    if (fresh) mirrorWanted = true;
    dom.mirrorBox.disabled = partners === null;
    dom.mirrorBox.checked = partners !== null && mirrorWanted;
    dom.mirrorBox.title = partners === null ? "This outline is not symmetric about the wind axis." : "";
    if (picked !== null && picked >= outline.length) picked = null;
  }

  function pushSnapshot(next: Point[], nextName: string | null = designName): void {
    stack = stack.slice(0, cursor + 1);
    stack.push({ outline: cloneOutline(next), name: nextName });
    cursor = stack.length - 1;
    outline = cloneOutline(next);
    designName = nextName;
    foilPreview = null;
    hoveredCorner = null;
    hoveredEdge = null;
    syncSymmetry(false);
    updateGuessNow();
    requestHint();
    syncUi();
    paint();
  }

  function updateGuessNow(): void {
    guessed = guesser ? guess(guesser, picture(activeOutline())) : null;
    const view = computeGaugeView(guessed, targets);
    dom.guessValue.textContent = view.valueText;
    dom.gaugeFill.style.width = view.fillPercent;
    dom.gaugeMarker.hidden = view.markerHidden;
    if (!view.markerHidden) {
      dom.gaugeMarker.style.left = view.fillPercent;
      dom.gaugeAi.style.left = view.aiPercent;
      dom.gaugeAi.title = view.aiTitle;
    }
    dom.gaugeStatus.textContent = view.statusText;
    dom.gaugeStatus.className = view.better ? "drafter-gauge-status better" : "drafter-gauge-status";
  }

  function queueGuess(): void {
    if (!guesser || guessQueued) return;
    guessQueued = true;
    requestAnimationFrame(() => {
      guessQueued = false;
      updateGuessNow();
    });
  }

  function shownHints(): (Push | null | undefined)[] | null {
    if (!dom.pushBox.checked || !hintFor || hintFor.outline !== activeOutline() || hintFor.partners !== lock()) {
      return null;
    }
    return hints;
  }

  function syncPoint(all = false): void {
    const shown = activeOutline();
    const corner = picked === null ? null : shown[picked];
    for (const field of Object.values(dom.fields)) field.disabled = corner === null;
    dom.addButton.disabled = shown.length >= config.maxVertices;
    dom.deleteButton.disabled = corner === null || shown.length <= 3;
    if (corner === null) {
      dom.pointName.textContent = "No point picked. Click a point, or press Tab.";
      for (const field of Object.values(dom.fields)) field.value = "";
      return;
    }
    const partner = lock()?.[picked!];
    const mirrored = partner === undefined ? "" : partner === picked ? ", on wind axis" : `, mirrored by #${partner + 1}`;
    const hint = shownHints()?.[picked!];
    const hintNote = hint
      ? ` (push out: ${hint.slope >= 0 ? "+" : ""}${(hint.slope * stepLength("plain")).toFixed(4)})`
      : "";
    dom.pointName.textContent = `Point ${picked! + 1} of ${shown.length}${mirrored}${hintNote}`;
    const { r, theta } = toPolar(corner);
    const put = (field: HTMLInputElement, value: string) => {
      if (all || document.activeElement !== field) field.value = value;
    };
    put(dom.fields.x, String(corner[0]));
    put(dom.fields.y, String(corner[1]));
    put(dom.fields.r, r.toFixed(3));
    put(dom.fields.t, theta.toFixed(1));
  }

  function syncUi(): void {
    const shown = activeOutline();
    dom.vertexCount.textContent = `${shown.length} / ${config.maxVertices} points`;
    dom.zoomLabel.textContent = `${Math.round(cam.zoom * 100)} %`;
    dom.undoButton.disabled = cursor <= 0;
    dom.redoButton.disabled = cursor >= stack.length - 1;
    syncPoint();
  }

  function requestHint(): void {
    if (!dom.pushBox.checked) {
      dom.pushSay.textContent = "";
      return;
    }
    if (!weights) {
      dom.pushSay.textContent = "The drag guesser did not load.";
      return;
    }
    const shown = activeOutline();
    const currentLock = lock();
    if (hintFor && hintFor.outline === shown && hintFor.partners === currentLock) return;
    if (!worker) {
      worker = new Worker(new URL("../hint.worker.ts", import.meta.url), { type: "module" });
      worker.postMessage({ weights } satisfies HintRequest);
      worker.addEventListener("message", (event: MessageEvent<HintAnswer>) => {
        const answer = event.data;
        if (answer.job !== hintJob) return;
        hints[answer.index] = answer.value;
        const done = hints.filter(v => v !== undefined).length;
        dom.pushSay.textContent = done === hints.length
          ? "Arrows show which way lowers the guesser's drag."
          : `Checking points (${done} / ${hints.length})...`;
        syncPoint();
        paint();
      });
    }
    hintJob++;
    hintFor = { outline: shown, partners: currentLock };
    hints = new Array(shown.length).fill(undefined);
    dom.pushSay.textContent = "Checking where to push...";
    worker.postMessage({ job: hintJob, outline: shown, partners: currentLock, config } satisfies HintRequest);
  }

  function stepHistory(delta: -1 | 1): void {
    const next = cursor + delta;
    if (next < 0 || next >= stack.length) return;
    cursor = next;
    outline = cloneOutline(stack[cursor].outline);
    designName = stack[cursor].name;
    hoveredCorner = null;
    hoveredEdge = null;
    syncSymmetry(false);
    dom.say.textContent = "";
    updateGuessNow();
    requestHint();
    syncUi();
    paint();
  }
  const doUndo = () => stepHistory(-1);
  const doRedo = () => stepHistory(1);

  function doAddPoint(): void {
    const result = insertCorner(outline, picked ?? 0, lock(), config.maxVertices);
    if ("error" in result) {
      dom.say.textContent = result.error;
      return;
    }
    picked = result.picked;
    dom.say.textContent = "";
    pushSnapshot(result.outline);
  }
  function doDeletePoint(): void {
    if (picked === null) return;
    const result = removeCorner(outline, picked, lock());
    if ("error" in result) {
      dom.say.textContent = result.error;
      return;
    }
    picked = result.picked;
    dom.say.textContent = "";
    pushSnapshot(result.outline);
  }

  const input = wireDrafterInput(dom, config, cam, {
    getOutline: () => outline,
    setOutline: next => { outline = next; },
    activeOutline,
    lock,
    getPicked: () => picked,
    setPicked: next => { picked = next; },
    getHoveredCorner: () => hoveredCorner,
    setHoveredCorner: next => { hoveredCorner = next; },
    getHoveredEdge: () => hoveredEdge,
    setHoveredEdge: next => { hoveredEdge = next; },
    setSnapped: next => { snapped = next; },
    pushSnapshot: next => pushSnapshot(next),
    doUndo,
    doRedo,
    doDeletePoint,
    queueGuess,
    updateGuessNow,
    syncPoint,
    syncUi,
    paint,
  });

  function paint(): void {
    if (!dom.dialog.open) return;
    paintDrafterCanvas({
      ctx: dom.ctx,
      canvas: dom.canvas,
      config,
      cam,
      shown: activeOutline(),
      bestGhost,
      snapped,
      picked,
      partner: picked === null ? undefined : lock()?.[picked],
      hoveredCorner,
      hoveredEdge,
      draggingIndex: input.draggingIndex(),
      hinted: shownHints(),
    });
  }

  for (const key of Object.keys(dom.sliders) as (keyof Airfoil)[]) {
    const { min, max, start } = AIRFOIL_RANGE[key];
    dom.sliders[key].min = String(min * PERCENT);
    dom.sliders[key].max = String(max * PERCENT);
    dom.sliders[key].step = key === "camberAt" ? "10" : "1";
    dom.sliders[key].value = String(start * PERCENT);
  }
  const foil = (): Airfoil => ({
    thickness: Number(dom.sliders.thickness.value) / PERCENT,
    camber: Number(dom.sliders.camber.value) / PERCENT,
    camberAt: Number(dom.sliders.camberAt.value) / PERCENT,
  });
  function syncSliders(): void {
    const f = foil();
    dom.sliderValues.thickness.value = Math.round(f.thickness * PERCENT) + " %";
    dom.sliderValues.camber.value = Math.round(f.camber * PERCENT) + " %";
    dom.sliderValues.camberAt.value = Math.round(f.camberAt * PERCENT) + " %";
    dom.sliders.camberAt.disabled = f.camber === 0;
    dom.starts.airfoil.textContent = nacaName(f);
  }
  syncSliders();

  for (const kind of Object.keys(dom.starts) as StartKind[]) {
    dom.starts[kind].addEventListener("click", () => {
      dom.say.textContent = "";
      picked = null;
      pushSnapshot(startShape(kind, foil()));
    });
  }
  for (const slider of Object.values(dom.sliders)) {
    slider.addEventListener("input", () => {
      syncSliders();
      foilPreview = startShape("airfoil", foil());
      queueGuess();
      paint();
    });
    slider.addEventListener("change", () => {
      syncSliders();
      const next = foilPreview ?? startShape("airfoil", foil());
      foilPreview = null;
      picked = null;
      dom.say.textContent = "";
      pushSnapshot(next);
    });
  }

  dom.undoButton.addEventListener("click", doUndo);
  dom.redoButton.addEventListener("click", doRedo);
  dom.addButton.addEventListener("click", doAddPoint);
  dom.deleteButton.addEventListener("click", doDeletePoint);
  dom.smoothButton.addEventListener("click", () => {
    const result = smoothOutline(outline, config, lock(), 0.28);
    if (!result.changed) {
      dom.say.textContent = "Already smooth within the cargo and box rules.";
      return;
    }
    dom.say.textContent = "Smoothed outline.";
    pushSnapshot(result.outline);
  });
  dom.resetButton.addEventListener("click", () => {
    picked = null;
    dom.say.textContent = "Reset to the shape you opened with.";
    pushSnapshot(openingOutline, openingName);
  });
  dom.bareButton.addEventListener("click", () => {
    picked = null;
    dom.say.textContent = "Reset to a 16-point ring around the bare cargo.";
    pushSnapshot(cargoOutline(START_CORNERS), null);
  });
  dom.zoomInButton.addEventListener("click", () => { cam.zoom = Math.min(8, cam.zoom * 1.4); syncUi(); paint(); });
  dom.zoomOutButton.addEventListener("click", () => { cam.zoom = Math.max(0.85, cam.zoom / 1.4); syncUi(); paint(); });
  dom.zoomFitButton.addEventListener("click", () => { resetCamera(cam); syncUi(); paint(); });
  dom.mirrorBox.addEventListener("change", () => { mirrorWanted = dom.mirrorBox.checked; requestHint(); syncPoint(); paint(); });
  dom.pushBox.addEventListener("change", () => { requestHint(); syncPoint(); paint(); });

  const io = wireDrafterIo(dom, config, {
    activeOutline,
    designName: () => designName,
    guessed: () => guessed,
    onImported: (points, nextName) => {
      resetCamera(cam);
      picked = 0;
      hoveredCorner = null;
      hoveredEdge = null;
      pushSnapshot(points, nextName);
    },
  });

  function close(): void {
    io.bumpImportToken();
    input.resetInteraction();
    snapped = null;
    foilPreview = null;
    io.setPasteOpen(false);
    dom.canvasWrap.classList.remove("drop-active");
    if (dom.dialog.open) dom.dialog.close();
  }
  dom.closeButton.addEventListener("click", close);
  dom.cancelButton.addEventListener("click", close);
  dom.applyButton.addEventListener("click", () => {
    const finalOutline = cloneOutline(activeOutline());
    const finalName = designName;
    close();
    hooks.apply(finalOutline, "edited outline", finalName);
  });

  new ResizeObserver(() => paint()).observe(dom.canvas);

  return {
    open(initial, best, name = null) {
      io.bumpImportToken();
      openingOutline = initial ? cloneOutline(initial) : cargoOutline(START_CORNERS);
      openingName = name && name !== "Bare cargo" ? name : null;
      designName = openingName;
      bestGhost = best;
      stack = [{ outline: cloneOutline(openingOutline), name: openingName }];
      cursor = 0;
      outline = cloneOutline(openingOutline);
      foilPreview = null;
      picked = 0;
      hoveredCorner = null;
      hoveredEdge = null;
      input.resetInteraction();
      snapped = null;
      resetCamera(cam);
      dom.say.textContent = "";
      dom.pasteText.value = "";
      io.setPasteOpen(false);
      dom.copyJsonButton.textContent = "Copy JSON";
      syncSymmetry(true);
      updateGuessNow();
      syncUi();
      dom.dialog.showModal();
      dom.canvas.focus({ preventScroll: true });
      requestHint();
      requestAnimationFrame(() => paint());
    },
    close,
    isOpen: () => dom.dialog.open,
  };
}
