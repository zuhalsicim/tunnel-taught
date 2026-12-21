// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import {
  buildLlmChallengePrompt, focusOn, funPreset, identityCamera, panBy, rescaleCamera, zoomAt, type Camera,
} from "../camera.ts";
import type { ToolMode } from "../draw.ts";
import type { Shape } from "../edit.ts";
import type { Panel } from "../panel.ts";
import { TUNNEL } from "../tunnel/config.ts";
import type { Point } from "../tunnel/types.ts";
import type { AppDom } from "./dom.ts";

export interface StageCameraCallbacks {
  panel: Panel;
  cancelPen(): void;
  onPreset(shape: Shape): void;
}

export function createStageCamera(dom: AppDom, cb: StageCameraCallbacks) {
  let toolMode: ToolMode = "draw";
  let camera: Camera = identityCamera();
  let lastViewportW = 0;
  let lastViewportH = 0;
  let spaceDown = false;
  let stagePan: { pointer: number; startX: number; startY: number; cam: Camera } | null = null;
  const stageTouches = new Map<number, Point>();
  let stagePinch: { dist: number; midX: number; midY: number; cam: Camera } | null = null;

  function dismissHint(): void {
    dom.stageHint.hidden = true;
  }

  function showStageHint(text: string): void {
    dom.stageHint.textContent = text;
    dom.stageHint.hidden = false;
  }

  function applyCamera(next: Camera): void {
    const vw = dom.stageViewport.clientWidth;
    const vh = dom.stageViewport.clientHeight;
    if (vw > 0 && vh > 0) {
      lastViewportW = vw;
      lastViewportH = vh;
    }
    camera = next;
    dom.stagePlane.style.transform = `translate(${camera.tx.toFixed(2)}px, ${camera.ty.toFixed(2)}px) scale(${camera.zoom.toFixed(4)})`;
    dom.zoomLabel.textContent = `${Math.round(camera.zoom * 100)} %`;
    dom.zoomOutButton.disabled = camera.zoom <= 1.001;
    dom.zoomFitButton.disabled = camera.zoom <= 1.001;
  }

  function setMoreOpen(open: boolean): void {
    dom.stageBarExtra.hidden = !open;
    dom.moreToolsDetails.open = open;
    dom.moreToggleButton.setAttribute("aria-expanded", String(open));
    dom.moreToggleButton.textContent = open ? "Less" : "More";
  }
  dom.moreToggleButton.addEventListener("click", () => setMoreOpen(Boolean(dom.stageBarExtra.hidden)));
  dom.moreToolsDetails.addEventListener("toggle", () => {
    dom.stageBarExtra.hidden = !dom.moreToolsDetails.open;
    dom.moreToggleButton.setAttribute("aria-expanded", String(dom.moreToolsDetails.open));
    dom.moreToggleButton.textContent = dom.moreToolsDetails.open ? "Less" : "More";
  });

  function setToolMode(next: ToolMode, announce = true): void {
    toolMode = next;
    dom.stageBox.dataset.mode = next;
    for (const [id, button] of Object.entries(dom.modeButtons) as [ToolMode, HTMLButtonElement][]) {
      button.setAttribute("aria-pressed", String(id === next));
    }
    cb.panel.setHandlesMode(next === "move");
    if (!announce) return;
    if (next === "mirror") showStageHint("Mirror on: draw the top or bottom half from nose to tail");
    else if (next === "move") showStageHint("Drag any point directly, or tap Focus to zoom closer");
    else if (next === "pan") showStageHint(camera.zoom > 1.01 ? "Drag to pan around the zoomed tunnel" : "Tap Focus or + to zoom in before panning");
    else showStageHint("Draw around the cargo, or tap Mirror to draw one side");
  }

  function focusCargo(): void {
    const vw = dom.stageViewport.clientWidth || 960;
    const vh = dom.stageViewport.clientHeight || 480;
    applyCamera(focusOn(vw, vh, TUNNEL, 0.9, 0, 2.2));
  }

  for (const [id, button] of Object.entries(dom.modeButtons) as [ToolMode, HTMLButtonElement][]) {
    button.addEventListener("click", () => setToolMode(id));
  }
  dom.zoomInButton.addEventListener("click", () => {
    const vw = dom.stageViewport.clientWidth || 960;
    const vh = dom.stageViewport.clientHeight || 480;
    applyCamera(zoomAt(camera, 1.35, vw / 2, vh / 2, vw, vh));
  });
  dom.zoomOutButton.addEventListener("click", () => {
    const vw = dom.stageViewport.clientWidth || 960;
    const vh = dom.stageViewport.clientHeight || 480;
    applyCamera(zoomAt(camera, 1 / 1.35, vw / 2, vh / 2, vw, vh));
  });
  dom.zoomFocusButton.addEventListener("click", focusCargo);
  dom.zoomFitButton.addEventListener("click", () => applyCamera(identityCamera()));
  dom.barUndoButton.addEventListener("click", () => cb.panel.undo());
  dom.barRedoButton.addEventListener("click", () => cb.panel.redo());
  dom.barSmoothButton.addEventListener("click", () => { if (cb.panel.smooth()) dismissHint(); });
  dom.engageFocusButton.addEventListener("click", () => {
    focusCargo();
    dom.stageBox.scrollIntoView({ behavior: "smooth", block: "center" });
  });
  dom.copyLlmPromptButton.addEventListener("click", () => {
    navigator.clipboard.writeText(buildLlmChallengePrompt(TUNNEL)).then(
      () => { dom.llmPromptSay.textContent = "Copied prompt. Paste the model's JSON into Outline editor -> Paste."; },
      () => { dom.llmPromptSay.textContent = "Copy failed."; },
    );
  });

  dom.startWallButton.addEventListener("click", () => {
    dismissHint();
    cb.onPreset({ outline: funPreset("wall", TUNNEL), name: "Blunt wall", label: "loaded blunt wall", own: true, entry: "You" });
  });
  dom.startReverseButton.addEventListener("click", () => {
    dismissHint();
    cb.onPreset({ outline: funPreset("reverse", TUNNEL), name: "Reverse drop", label: "loaded reverse drop", own: true, entry: "You" });
  });
  dom.startRandomButton.addEventListener("click", () => {
    dismissHint();
    cb.onPreset({ outline: funPreset("random", TUNNEL), name: "Random fairing", label: "rolled random fairing", own: true, entry: "You" });
  });

  dom.stageBox.dataset.mode = toolMode;
  applyCamera(identityCamera());

  window.addEventListener("resize", () => {
    const vw = dom.stageViewport.clientWidth;
    const vh = dom.stageViewport.clientHeight;
    if (vw > 0 && vh > 0 && lastViewportW > 0 && lastViewportH > 0) {
      applyCamera(rescaleCamera(camera, lastViewportW, lastViewportH, vw, vh));
    }
  });

  dom.stageViewport.addEventListener("wheel", event => {
    if (!(event.ctrlKey || event.metaKey || camera.zoom > 1.001)) return;
    event.preventDefault();
    const rect = dom.stageViewport.getBoundingClientRect();
    const factor = event.deltaY < 0 ? 1.18 : 1 / 1.18;
    applyCamera(zoomAt(camera, factor, event.clientX - rect.left, event.clientY - rect.top, rect.width, rect.height));
  }, { passive: false });

  document.addEventListener("keydown", event => {
    if (
      event.code === "Space"
      && !(event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement || event.target instanceof HTMLButtonElement)
    ) {
      spaceDown = true;
    }
  });
  document.addEventListener("keyup", event => { if (event.code === "Space") spaceDown = false; });
  window.addEventListener("blur", () => { spaceDown = false; });

  function viewportPoint(event: PointerEvent): Point {
    const rect = dom.stageViewport.getBoundingClientRect();
    return [event.clientX - rect.left, event.clientY - rect.top];
  }

  dom.stageViewport.addEventListener("pointerdown", event => {
    const [px, py] = viewportPoint(event);
    if (event.pointerType === "touch") {
      stageTouches.set(event.pointerId, [px, py]);
      if (stageTouches.size === 2) {
        cb.cancelPen();
        cb.panel.cancel();
        stagePan = null;
        const pts = [...stageTouches.values()];
        stagePinch = {
          dist: Math.max(12, Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])),
          midX: (pts[0][0] + pts[1][0]) / 2,
          midY: (pts[0][1] + pts[1][1]) / 2,
          cam: { ...camera },
        };
        event.stopPropagation();
        return;
      }
      if (stageTouches.size > 2) return;
    }
    const wantsPan = toolMode === "pan" || spaceDown || (event.pointerType === "mouse" && event.button === 1);
    if (!wantsPan) return;
    stagePan = { pointer: event.pointerId, startX: px, startY: py, cam: { ...camera } };
    dom.stageBox.classList.add("panning");
    try { dom.stageViewport.setPointerCapture(event.pointerId); } catch { /* capture unsupported */ }
  }, true);

  dom.stageViewport.addEventListener("pointermove", event => {
    const [px, py] = viewportPoint(event);
    if (event.pointerType === "touch" && stageTouches.has(event.pointerId)) {
      stageTouches.set(event.pointerId, [px, py]);
      if (stagePinch && stageTouches.size === 2) {
        const pts = [...stageTouches.values()];
        const dist = Math.max(12, Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]));
        const midX = (pts[0][0] + pts[1][0]) / 2;
        const midY = (pts[0][1] + pts[1][1]) / 2;
        const vw = dom.stageViewport.clientWidth || 1;
        const vh = dom.stageViewport.clientHeight || 1;
        const zoomed = zoomAt(stagePinch.cam, dist / stagePinch.dist, stagePinch.midX, stagePinch.midY, vw, vh);
        applyCamera(panBy(zoomed, midX - stagePinch.midX, midY - stagePinch.midY, vw, vh));
        return;
      }
    }
    if (stagePan && stagePan.pointer === event.pointerId) {
      const vw = dom.stageViewport.clientWidth || 1;
      const vh = dom.stageViewport.clientHeight || 1;
      applyCamera(panBy(stagePan.cam, px - stagePan.startX, py - stagePan.startY, vw, vh));
    }
  });

  function endStagePointer(event: PointerEvent): void {
    if (event.pointerType === "touch") {
      stageTouches.delete(event.pointerId);
      if (stagePinch && stageTouches.size < 2) stagePinch = null;
    }
    if (stagePan && stagePan.pointer === event.pointerId) {
      stagePan = null;
      dom.stageBox.classList.remove("panning");
    }
  }
  dom.stageViewport.addEventListener("pointerup", endStagePointer);
  dom.stageViewport.addEventListener("pointercancel", endStagePointer);

  return {
    dismissHint,
    showStageHint,
    getToolMode: () => toolMode,
    getZoom: () => camera.zoom,
    isGestureActive: () => stagePan !== null || stagePinch !== null,
    blocksPen: () => toolMode === "pan" || stageTouches.size >= 2 || spaceDown,
  };
}
