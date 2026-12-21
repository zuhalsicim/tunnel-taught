// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { Airfoil, StartKind } from "../shapes.ts";

function byId<T extends HTMLElement>(id: string, kind: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof kind)) throw new Error(`index.html has no #${id} of the expected kind.`);
  return element;
}

export function queryDrafterDom() {
  const dialog = byId("drafter", HTMLDialogElement);
  const canvasWrap = byId("drafter-canvas-wrap", HTMLElement);
  const canvas = byId("drafter-canvas", HTMLCanvasElement);
  const closeButton = byId("drafter-close", HTMLButtonElement);
  const cancelButton = byId("drafter-cancel", HTMLButtonElement);
  const applyButton = byId("drafter-apply", HTMLButtonElement);
  const resetButton = byId("drafter-reset", HTMLButtonElement);
  const bareButton = byId("drafter-bare", HTMLButtonElement);
  const undoButton = byId("drafter-undo", HTMLButtonElement);
  const redoButton = byId("drafter-redo", HTMLButtonElement);
  const addButton = byId("drafter-add", HTMLButtonElement);
  const deleteButton = byId("drafter-delete", HTMLButtonElement);
  const smoothButton = byId("drafter-smooth", HTMLButtonElement);
  const zoomOutButton = byId("drafter-zoom-out", HTMLButtonElement);
  const zoomFitButton = byId("drafter-zoom-fit", HTMLButtonElement);
  const zoomInButton = byId("drafter-zoom-in", HTMLButtonElement);
  const zoomLabel = byId("drafter-zoom-label", HTMLElement);
  const vertexCount = byId("drafter-count", HTMLElement);
  const guessValue = byId("drafter-guess", HTMLElement);
  const gaugeFill = byId("drafter-gauge-fill", HTMLElement);
  const gaugeMarker = byId("drafter-gauge-marker", HTMLElement);
  const gaugeAi = byId("drafter-gauge-ai", HTMLElement);
  const gaugeStatus = byId("drafter-gauge-status", HTMLElement);
  const pointName = byId("drafter-point-name", HTMLElement);
  const say = byId("drafter-say", HTMLElement);
  const mirrorBox = byId("drafter-mirror", HTMLInputElement);
  const snapBox = byId("drafter-snap", HTMLInputElement);
  const pushBox = byId("drafter-push", HTMLInputElement);
  const pushSay = byId("drafter-push-say", HTMLElement);
  const importButton = byId("drafter-import", HTMLButtonElement);
  const importFileInput = byId("drafter-import-file", HTMLInputElement);
  const pasteToggleButton = byId("drafter-paste-toggle", HTMLButtonElement);
  const pasteBox = byId("drafter-paste-box", HTMLElement);
  const pasteText = byId("drafter-paste-text", HTMLTextAreaElement);
  const pasteLoadButton = byId("drafter-paste-load", HTMLButtonElement);
  const pasteCancelButton = byId("drafter-paste-cancel", HTMLButtonElement);
  const exportJsonButton = byId("drafter-export-json", HTMLButtonElement);
  const exportCsvButton = byId("drafter-export-csv", HTMLButtonElement);
  const copyJsonButton = byId("drafter-copy-json", HTMLButtonElement);
  const fields = {
    x: byId("drafter-x", HTMLInputElement),
    y: byId("drafter-y", HTMLInputElement),
    r: byId("drafter-r", HTMLInputElement),
    t: byId("drafter-t", HTMLInputElement),
  };
  const starts: Record<StartKind, HTMLButtonElement> = {
    teardrop: byId("drafter-start-teardrop", HTMLButtonElement),
    ellipse: byId("drafter-start-ellipse", HTMLButtonElement),
    wedge: byId("drafter-start-wedge", HTMLButtonElement),
    airfoil: byId("drafter-start-airfoil", HTMLButtonElement),
  };
  const sliders: Record<keyof Airfoil, HTMLInputElement> = {
    thickness: byId("drafter-foil-thickness", HTMLInputElement),
    camber: byId("drafter-foil-camber", HTMLInputElement),
    camberAt: byId("drafter-foil-camber-at", HTMLInputElement),
  };
  const sliderValues: Record<keyof Airfoil, HTMLOutputElement> = {
    thickness: byId("drafter-foil-thickness-value", HTMLOutputElement),
    camber: byId("drafter-foil-camber-value", HTMLOutputElement),
    camberAt: byId("drafter-foil-camber-at-value", HTMLOutputElement),
  };
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("The outline editor canvas has no 2D drawing context.");

  return {
    dialog,
    canvasWrap,
    canvas,
    ctx,
    closeButton,
    cancelButton,
    applyButton,
    resetButton,
    bareButton,
    undoButton,
    redoButton,
    addButton,
    deleteButton,
    smoothButton,
    zoomOutButton,
    zoomFitButton,
    zoomInButton,
    zoomLabel,
    vertexCount,
    guessValue,
    gaugeFill,
    gaugeMarker,
    gaugeAi,
    gaugeStatus,
    pointName,
    say,
    mirrorBox,
    snapBox,
    pushBox,
    pushSay,
    importButton,
    importFileInput,
    pasteToggleButton,
    pasteBox,
    pasteText,
    pasteLoadButton,
    pasteCancelButton,
    exportJsonButton,
    exportCsvButton,
    copyJsonButton,
    fields,
    starts,
    sliders,
    sliderValues,
  };
}

export type DrafterDom = ReturnType<typeof queryDrafterDom>;
