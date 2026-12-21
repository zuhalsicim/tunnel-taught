// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { Push } from "../hint.ts";
import type { HintAnswer, HintRequest } from "../hint.worker.ts";
import { AIRFOIL_RANGE, startShape, type Airfoil, type StartKind } from "../shapes.ts";
import type { Outline, TunnelConfig } from "../tunnel/types.ts";
import { nacaName, PERCENT, type PanelDom } from "./dom.ts";

export interface StartingShapeCallbacks {
  onSliderInput(previewOutline: Outline): void;
  onCommitStart(outline: Outline, label: string, mergeKey: string | null): void;
}

export function wireStartingShapes(dom: PanelDom, cb: StartingShapeCallbacks): void {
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

  function showSliders(): void {
    const f = foil();
    dom.sliderValues.thickness.value = Math.round(f.thickness * PERCENT) + " %";
    dom.sliderValues.camber.value = Math.round(f.camber * PERCENT) + " %";
    dom.sliderValues.camberAt.value = Math.round(f.camberAt * PERCENT) + " %";
    dom.sliders.camberAt.disabled = f.camber === 0;
    dom.starts.airfoil.textContent = nacaName(f);
  }
  showSliders();

  function startFrom(kind: StartKind, key: string | null): void {
    const label = kind === "airfoil"
      ? "started from " + nacaName(foil())
      : "started from " + (kind === "ellipse" ? "an " : "a ") + kind;
    cb.onCommitStart(startShape(kind, foil()), label, key);
  }

  for (const kind of Object.keys(dom.starts) as StartKind[]) {
    dom.starts[kind].addEventListener("click", () => startFrom(kind, null));
  }
  for (const [name, slider] of Object.entries(dom.sliders)) {
    slider.addEventListener("input", () => {
      showSliders();
      cb.onSliderInput(startShape("airfoil", foil()));
    });
    slider.addEventListener("change", () => startFrom("airfoil", "airfoil " + name));
  }
}

export interface HinterCallbacks {
  currentOutline(): Outline;
  currentLock(): number[] | null;
  isBusy(): boolean;
  pickedIndex(): number | null;
  onPointUpdated(): void;
}

export function createPanelHinter(
  dom: PanelDom,
  config: TunnelConfig,
  weights: Float32Array | null,
  cb: HinterCallbacks,
) {
  let worker: Worker | null = null;
  let hintJob = 0;
  let hintFor: { outline: Outline; partners: number[] | null } | null = null;
  let hints: (Push | null | undefined)[] = [];

  dom.pushBox.disabled = weights === null;
  if (weights === null) dom.pushBox.title = "The school's guesser did not load.";

  function showHint(): void {
    const known = hints.filter(value => value !== undefined).length;
    dom.pushSay.textContent = known < hints.length
      ? "Asking the school's guesser about point " + (known + 1) + " of " + hints.length + "."
      : "From the school's guesser, not the tunnel. The darker a point, the more pushing it changes the guessed"
        + " drag; arrows on the strongest quarter point the way that lowers it.";
  }

  function requestHint(): void {
    if (!dom.pushBox.checked || !worker || cb.isBusy()) return;
    const outline = cb.currentOutline();
    const partners = cb.currentLock();
    if (hintFor && hintFor.outline === outline && hintFor.partners === partners) return;
    hintFor = { outline, partners };
    hints = outline.map(() => undefined);
    worker.postMessage({ job: ++hintJob, outline, partners, config } satisfies HintRequest);
    showHint();
  }

  dom.pushBox.addEventListener("change", () => {
    dom.pushKey.hidden = !dom.pushBox.checked;
    if (dom.pushBox.checked && !worker && weights) {
      worker = new Worker(new URL("../hint.worker.ts", import.meta.url), { type: "module" });
      worker.postMessage({ weights } satisfies HintRequest);
      worker.addEventListener("message", (event: MessageEvent<HintAnswer>) => {
        const { job, index, value } = event.data;
        if (job !== hintJob) return;
        hints[index] = value;
        showHint();
        if (index === cb.pickedIndex()) cb.onPointUpdated();
      });
    }
    if (!dom.pushBox.checked && worker) {
      worker.postMessage({ job: ++hintJob, outline: [], partners: null, config } satisfies HintRequest);
      hintFor = null;
      hints = [];
    }
    cb.onPointUpdated();
  });

  function shownHints(): (Push | null | undefined)[] | null {
    return dom.pushBox.checked && !cb.isBusy()
      && hintFor?.outline === cb.currentOutline()
      && hintFor.partners === cb.currentLock()
      ? hints
      : null;
  }

  return { requestHint, shownHints };
}
