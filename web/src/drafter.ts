// The zoomed-in outline editor: a calm geometry sheet focused on the build box so visitors can
// move every vertex to 0.001 D, add/remove/smooth points, see live School drag guesses against the
// AI target, and send the finished fairing straight into the wind tunnel.
import {
  CARGO_RADIUS, cargoOutline, clampToBox, fromPolar, insertCorner, mirrorPartners, moveCorner,
  moveProblem, nudged, removeCorner, round3, sameCorners, smoothOutline, stepLength, toPolar,
  type StepSize,
} from "./edit.ts";
import { outwardNormals, shade, type Push } from "./hint.ts";
import type { HintAnswer, HintRequest } from "./hint.worker.ts";
import {
  downloadTextFile, exportFileName, parseDesign, readDesignFile, serializeDesignCsv, serializeDesignJson,
  type ParseDesignResult,
} from "./io.ts";
import { guess, picture, type Guesser } from "./school.ts";
import { AIRFOIL_RANGE, startShape, type Airfoil, type StartKind } from "./shapes.ts";
import { CLEARANCE_RADIUS, gridStep, SNAP_PIXELS, snapPoint, type Snapped } from "./snap.ts";
import type { Outline, Point, TunnelConfig } from "./tunnel/types.ts";

export interface DrafterTargets {
  bare: number;
  bestAi: number;
  bestAiName: string;
  search: number;
}

export interface DrafterHooks {
  /** Commits the sculpted outline into the wind tunnel when the visitor clicks "Test in wind tunnel". */
  apply(outline: Outline, label: string, name?: string | null): void;
}

export interface Drafter {
  open(initial: Outline | null, best: { outline: Outline; drag: number } | null, name?: string | null): void;
  close(): void;
  isOpen(): boolean;
}

const INK = "#141619", PICKED = "#b4380b", PAPER = "#faf8f5", COLD = "#1f4e9c", BETTER = "#1f6f54";
const START_CORNERS = 16;
const HANDLE_R = 5.5, HANDLE_PICKED_R = 7.5;
const REACH = { mouse: 12, pen: 16, touch: 24 } as const;
const ARROWS: Record<string, Point> = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };

function byId<T extends HTMLElement>(id: string, kind: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof kind)) throw new Error(`index.html has no #${id} of the expected kind.`);
  return element;
}

function cloneOutline(outline: Outline): Point[] {
  return outline.map(([x, y]): Point => [x, y]);
}

function pointToSegmentDistance(px: number, py: number, ax: number, ay: number, bx: number, by: number): number {
  const dx = bx - ax, dy = by - ay;
  const len2 = dx * dx + dy * dy;
  const t = len2 === 0 ? 0 : Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

function tryCapture(canvas: HTMLCanvasElement, pointerId: number): void {
  try {
    canvas.setPointerCapture(pointerId);
  } catch {
    // Synthetic or mobile WebView pointers without capture still move inside the canvas.
  }
}

export function attachDrafter(
  config: TunnelConfig,
  guesser: Guesser | null,
  weights: Float32Array | null,
  targets: DrafterTargets,
  hooks: DrafterHooks,
): Drafter {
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

  // ---- Editor state.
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
  let importToken = 0;
  let snapped: Snapped | null = null;
  let drag: { index: number; before: Point[]; pointer: number; offset: Point } | null = null;
  let pan: { pointer: number; startX: number; startY: number; cx: number; cy: number } | null = null;
  const activeTouches = new Map<number, Point>();
  let pinch: { dist: number; midX: number; midY: number; zoom: number; baseScale: number; cx: number; cy: number } | null = null;
  let foilPreview: Point[] | null = null;
  let guessed: number | null = null;
  let guessQueued = false;
  let worker: Worker | null = null;
  let hintJob = 0;
  let hintFor: { outline: Outline; partners: number[] | null } | null = null;
  let hints: (Push | null | undefined)[] = [];

  // Camera: centred on the build box [-3, 9] x [-2, 2] with comfortable margins.
  const boxCenterX = (config.xMin + config.xMax) / 2;
  const boxWidth = config.xMax - config.xMin + 1.4;
  const boxHeight = config.yMax * 2 + 1.4;
  let zoom = 1;
  let camX = boxCenterX;
  let camY = 0;

  function viewMetrics(): { width: number; height: number; dpr: number; scale: number } {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(300, rect.width || 800);
    const height = Math.max(220, rect.height || 460);
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const targetW = Math.round(width * dpr);
    const targetH = Math.round(height * dpr);
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
    }
    const baseScale = Math.min(width / boxWidth, height / boxHeight);
    return { width, height, dpr, scale: baseScale * zoom };
  }

  function toScreen([x, y]: Point, m = viewMetrics()): Point {
    return [m.width / 2 + (x - camX) * m.scale, m.height / 2 - (y - camY) * m.scale];
  }

  function toTunnel(sx: number, sy: number, m = viewMetrics()): Point {
    return [camX + (sx - m.width / 2) / m.scale, camY - (sy - m.height / 2) / m.scale];
  }

  function lock(): number[] | null {
    return mirrorBox.checked ? partners : null;
  }

  function activeOutline(): Outline {
    return foilPreview ?? outline;
  }

  function syncSymmetry(fresh: boolean): void {
    partners = mirrorPartners(outline);
    if (fresh) mirrorWanted = true;
    mirrorBox.disabled = partners === null;
    mirrorBox.checked = partners !== null && mirrorWanted;
    mirrorBox.title = partners === null ? "This outline is not symmetric about the wind axis." : "";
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
    syncGauge();
  }

  function queueGuess(): void {
    if (!guesser || guessQueued) return;
    guessQueued = true;
    requestAnimationFrame(() => {
      guessQueued = false;
      updateGuessNow();
    });
  }

  function syncGauge(): void {
    if (guessed === null) {
      guessValue.textContent = "–";
      gaugeStatus.textContent = "Guesser unavailable; test directly in the wind tunnel.";
      gaugeFill.style.width = "0%";
      gaugeMarker.hidden = true;
      return;
    }
    guessValue.textContent = guessed.toFixed(3);
    const low = Math.min(targets.search, targets.bestAi) - 0.06;
    const high = targets.bare + 0.15;
    const pct = (v: number) => Math.max(0, Math.min(100, (1 - (v - low) / (high - low)) * 100));
    const gPct = pct(guessed);
    const aiPct = pct(targets.bestAi);
    gaugeFill.style.width = gPct.toFixed(1) + "%";
    gaugeMarker.hidden = false;
    gaugeMarker.style.left = gPct.toFixed(1) + "%";
    gaugeAi.style.left = aiPct.toFixed(1) + "%";
    gaugeAi.title = `${targets.bestAiName}: ${targets.bestAi.toFixed(3)}`;

    const diffAi = guessed - targets.bestAi;
    const diffBare = 100 * (guessed / targets.bare - 1);
    if (diffAi <= 0) {
      gaugeStatus.textContent = `${Math.abs(diffAi).toFixed(3)} below ${targets.bestAiName} (${Math.abs(diffBare).toFixed(1)} % less drag than bare cargo).`;
      gaugeStatus.className = "drafter-gauge-status better";
    } else {
      gaugeStatus.textContent = `${diffAi.toFixed(3)} above ${targets.bestAiName} (${diffBare <= 0 ? Math.abs(diffBare).toFixed(1) + " % less" : diffBare.toFixed(1) + " % more"} than bare cargo).`;
      gaugeStatus.className = "drafter-gauge-status";
    }
  }

  function syncPoint(all = false): void {
    const shown = activeOutline();
    const corner = picked === null ? null : shown[picked];
    for (const field of Object.values(fields)) field.disabled = corner === null;
    addButton.disabled = shown.length >= config.maxVertices;
    deleteButton.disabled = corner === null || shown.length <= 3;
    if (corner === null) {
      pointName.textContent = "No point picked. Click a point, or press Tab.";
      for (const field of Object.values(fields)) field.value = "";
      return;
    }
    const partner = lock()?.[picked!];
    const mirrored = partner === undefined ? "" : partner === picked ? ", on wind axis" : `, mirrored by #${partner + 1}`;
    const hint = shownHints()?.[picked!];
    const hintNote = hint
      ? ` (push out: ${hint.slope >= 0 ? "+" : ""}${(hint.slope * stepLength("plain")).toFixed(4)})`
      : "";
    pointName.textContent = `Point ${picked! + 1} of ${shown.length}${mirrored}${hintNote}`;
    const { r, theta } = toPolar(corner);
    const put = (field: HTMLInputElement, value: string) => {
      if (all || document.activeElement !== field) field.value = value;
    };
    put(fields.x, String(corner[0]));
    put(fields.y, String(corner[1]));
    put(fields.r, r.toFixed(3));
    put(fields.t, theta.toFixed(1));
  }

  function syncUi(): void {
    const shown = activeOutline();
    vertexCount.textContent = `${shown.length} / ${config.maxVertices} points`;
    zoomLabel.textContent = `${Math.round(zoom * 100)} %`;
    undoButton.disabled = cursor <= 0;
    redoButton.disabled = cursor >= stack.length - 1;
    syncPoint();
  }

  // ---- Hint worker ("Where to push").
  function shownHints(): (Push | null | undefined)[] | null {
    if (!pushBox.checked || !hintFor || hintFor.outline !== activeOutline() || hintFor.partners !== lock()) {
      return null;
    }
    return hints;
  }

  function requestHint(): void {
    if (!pushBox.checked) {
      pushSay.textContent = "";
      return;
    }
    if (!weights) {
      pushSay.textContent = "The drag guesser did not load.";
      return;
    }
    const shown = activeOutline();
    const currentLock = lock();
    if (hintFor && hintFor.outline === shown && hintFor.partners === currentLock) return;
    if (!worker) {
      worker = new Worker(new URL("./hint.worker.ts", import.meta.url), { type: "module" });
      worker.postMessage({ weights } satisfies HintRequest);
      worker.addEventListener("message", (event: MessageEvent<HintAnswer>) => {
        const answer = event.data;
        if (answer.job !== hintJob) return;
        hints[answer.index] = answer.value;
        const done = hints.filter(v => v !== undefined).length;
        pushSay.textContent = done === hints.length
          ? "Arrows show which way lowers the guesser's drag."
          : `Checking points (${done} / ${hints.length})...`;
        syncPoint();
        paint();
      });
    }
    hintJob++;
    hintFor = { outline: shown, partners: currentLock };
    hints = new Array(shown.length).fill(undefined);
    pushSay.textContent = "Checking where to push...";
    const message: HintRequest = { job: hintJob, outline: shown, partners: currentLock, config };
    worker.postMessage(message);
  }

  // ---- Airfoil sliders.
  const PERCENT = 100;
  for (const key of Object.keys(sliders) as (keyof Airfoil)[]) {
    const { min, max, start } = AIRFOIL_RANGE[key];
    sliders[key].min = String(min * PERCENT);
    sliders[key].max = String(max * PERCENT);
    sliders[key].step = key === "camberAt" ? "10" : "1";
    sliders[key].value = String(start * PERCENT);
  }
  const foil = (): Airfoil => ({
    thickness: Number(sliders.thickness.value) / PERCENT,
    camber: Number(sliders.camber.value) / PERCENT,
    camberAt: Number(sliders.camberAt.value) / PERCENT,
  });
  function nacaName({ thickness, camber, camberAt }: Airfoil): string {
    const m = Math.round(camber * PERCENT), p = Math.round(camberAt * 10);
    return "NACA " + (m === 0 ? "00" : String(m) + p) + String(Math.round(thickness * PERCENT)).padStart(2, "0");
  }
  function syncSliders(): void {
    const f = foil();
    sliderValues.thickness.value = Math.round(f.thickness * PERCENT) + " %";
    sliderValues.camber.value = Math.round(f.camber * PERCENT) + " %";
    sliderValues.camberAt.value = Math.round(f.camberAt * PERCENT) + " %";
    sliders.camberAt.disabled = f.camber === 0;
    starts.airfoil.textContent = nacaName(f);
  }
  syncSliders();

  for (const kind of Object.keys(starts) as StartKind[]) {
    starts[kind].addEventListener("click", () => {
      say.textContent = "";
      picked = null;
      const next = startShape(kind, foil());
      pushSnapshot(next);
    });
  }
  for (const slider of Object.values(sliders)) {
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
      say.textContent = "";
      pushSnapshot(next);
    });
  }

  // ---- Canvas painting.
  function paint(): void {
    if (!dialog.open) return;
    const m = viewMetrics();
    const { width, height, dpr, scale } = m;
    ctx!.save();
    ctx!.scale(dpr, dpr);
    ctx!.fillStyle = PAPER;
    ctx!.fillRect(0, 0, width, height);

    // Coordinate grid.
    const step = gridStep(scale);
    const [leftX, topY] = toTunnel(0, 0, m);
    const [rightX, bottomY] = toTunnel(width, height, m);
    const xStart = Math.ceil(leftX / step) * step;
    const yStart = Math.ceil(bottomY / step) * step;

    ctx!.lineWidth = 1;
    for (let x = xStart; x <= rightX + 1e-9; x += step) {
      const sx = Math.round(toScreen([x, 0], m)[0]) + 0.5;
      const major = Math.abs(x - Math.round(x)) < 1e-6;
      ctx!.strokeStyle = snapped?.x !== null && snapped?.x !== undefined && Math.abs(snapped.x - x) < 1e-6
        ? "rgba(180,56,11,0.75)"
        : major ? "rgba(20,22,25,0.14)" : "rgba(20,22,25,0.06)";
      ctx!.beginPath();
      ctx!.moveTo(sx, 0);
      ctx!.lineTo(sx, height);
      ctx!.stroke();
      if (major) {
        ctx!.fillStyle = "rgba(92,94,98,0.8)";
        ctx!.font = "11px ui-monospace, Consolas, monospace";
        ctx!.textAlign = "left";
        ctx!.textBaseline = "top";
        ctx!.fillText(String(Math.round(x)), sx + 3, 6);
      }
    }
    for (let y = yStart; y <= topY + 1e-9; y += step) {
      const sy = Math.round(toScreen([0, y], m)[1]) + 0.5;
      const isAxis = Math.abs(y) < 1e-6;
      const major = Math.abs(y - Math.round(y)) < 1e-6;
      ctx!.strokeStyle = snapped?.y !== null && snapped?.y !== undefined && Math.abs(snapped.y - y) < 1e-6
        ? "rgba(180,56,11,0.75)"
        : isAxis ? "rgba(20,22,25,0.28)" : major ? "rgba(20,22,25,0.14)" : "rgba(20,22,25,0.06)";
      ctx!.beginPath();
      if (isAxis) ctx!.setLineDash([4, 4]);
      ctx!.moveTo(0, sy);
      ctx!.lineTo(width, sy);
      ctx!.stroke();
      ctx!.setLineDash([]);
      if (major && !isAxis) {
        ctx!.fillStyle = "rgba(92,94,98,0.8)";
        ctx!.font = "11px ui-monospace, Consolas, monospace";
        ctx!.textAlign = "left";
        ctx!.textBaseline = "bottom";
        ctx!.fillText(String(Math.round(y)), 6, sy - 2);
      }
    }

    // Build box.
    const [bx1, by1] = toScreen([config.xMin, config.yMax], m);
    const [bx2, by2] = toScreen([config.xMax, -config.yMax], m);
    ctx!.setLineDash([6, 6]);
    ctx!.lineWidth = 1.2;
    ctx!.strokeStyle = "rgba(20,22,25,0.45)";
    ctx!.strokeRect(bx1, by1, bx2 - bx1, by2 - by1);
    ctx!.setLineDash([]);

    // Wind indicator.
    ctx!.fillStyle = "rgba(20,22,25,0.55)";
    ctx!.font = "12px ui-sans-serif, Segoe UI, sans-serif";
    ctx!.textAlign = "left";
    ctx!.textBaseline = "bottom";
    ctx!.fillText("wind →", Math.max(10, bx1 + 4), Math.max(24, by1 - 6));

    // Clearance ring & cargo circle.
    const [cx, cy] = toScreen([0, 0], m);
    ctx!.beginPath();
    ctx!.setLineDash([3, 3]);
    ctx!.arc(cx, cy, CLEARANCE_RADIUS * scale, 0, 2 * Math.PI);
    ctx!.strokeStyle = snapped?.circle ? "rgba(180,56,11,0.85)" : "rgba(20,22,25,0.24)";
    ctx!.lineWidth = snapped?.circle ? 1.5 : 1;
    ctx!.stroke();
    ctx!.setLineDash([]);

    ctx!.beginPath();
    ctx!.arc(cx, cy, CARGO_RADIUS * scale, 0, 2 * Math.PI);
    ctx!.fillStyle = INK;
    ctx!.fill();
    ctx!.fillStyle = PAPER;
    ctx!.font = `600 ${Math.max(10, Math.min(14, Math.round(scale * 0.24)))}px ui-sans-serif, Segoe UI, sans-serif`;
    ctx!.textAlign = "center";
    ctx!.textBaseline = "middle";
    ctx!.fillText("cargo", cx, cy);

    const shown = activeOutline();

    // Ghost of the visitor's best measured shape.
    if (bestGhost && !sameCorners(bestGhost.outline, shown)) {
      ctx!.beginPath();
      bestGhost.outline.forEach((pt, idx) => {
        const [sx, sy] = toScreen(pt, m);
        if (idx === 0) ctx!.moveTo(sx, sy);
        else ctx!.lineTo(sx, sy);
      });
      ctx!.closePath();
      ctx!.setLineDash([5, 5]);
      ctx!.lineWidth = 1.4;
      ctx!.strokeStyle = "rgba(31, 111, 84, 0.58)";
      ctx!.stroke();
      ctx!.setLineDash([]);
      const right = bestGhost.outline.reduce((far, pt) => pt[0] > far[0] ? pt : far);
      const [lx, ly] = toScreen(right, m);
      ctx!.fillStyle = BETTER;
      ctx!.font = "12px ui-monospace, Consolas, monospace";
      ctx!.textAlign = "left";
      ctx!.textBaseline = "middle";
      ctx!.fillText(`your best ${bestGhost.drag.toFixed(3)}`, lx + 8, ly);
    }

    // Main fairing polygon.
    ctx!.beginPath();
    shown.forEach((pt, idx) => {
      const [sx, sy] = toScreen(pt, m);
      if (idx === 0) ctx!.moveTo(sx, sy);
      else ctx!.lineTo(sx, sy);
    });
    ctx!.closePath();
    ctx!.fillStyle = "rgba(20,22,25,0.08)";
    ctx!.fill();
    ctx!.lineWidth = 2;
    ctx!.strokeStyle = INK;
    ctx!.stroke();

    // Hovered edge midpoint "+" insertion handle.
    if (hoveredEdge !== null && hoveredEdge < shown.length && !drag && shown.length < config.maxVertices) {
      const a = shown[hoveredEdge], b = shown[(hoveredEdge + 1) % shown.length];
      const [mx, my] = toScreen([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], m);
      ctx!.beginPath();
      ctx!.arc(mx, my, 7, 0, 2 * Math.PI);
      ctx!.fillStyle = PAPER;
      ctx!.fill();
      ctx!.lineWidth = 1.5;
      ctx!.strokeStyle = COLD;
      ctx!.stroke();
      ctx!.beginPath();
      ctx!.moveTo(mx - 3.5, my);
      ctx!.lineTo(mx + 3.5, my);
      ctx!.moveTo(mx, my - 3.5);
      ctx!.lineTo(mx, my + 3.5);
      ctx!.stroke();
    }

    // "Where to push" sensitivity arrows.
    const hinted = shownHints();
    const sizes = (hinted ?? []).map(v => v ? Math.abs(v.slope) : 0);
    const largest = Math.max(0, ...sizes);
    if (hinted && largest > 0) {
      const strong = [...sizes].sort((a, b) => b - a)[Math.max(0, Math.floor(sizes.length / 4) - 1)] ?? Infinity;
      const normals = outwardNormals(shown);
      ctx!.beginPath();
      hinted.forEach((value, idx) => {
        const normal = normals[idx];
        if (!value || value.slope === 0 || Math.abs(value.slope) < strong || !normal) return;
        const way = value.slope < 0 ? 1 : -1;
        if (!(way > 0 ? value.out : value.in)) return;
        const dx = way * normal[0], dy = -way * normal[1];
        const [sx, sy] = toScreen(shown[idx], m);
        const from = HANDLE_R + 3, to = from + 16, head = 5;
        const tx = sx + dx * to, ty = sy + dy * to;
        ctx!.moveTo(sx + dx * from, sy + dy * from);
        ctx!.lineTo(tx, ty);
        ctx!.moveTo(tx - head * (dx - 0.6 * dy), ty - head * (dy + 0.6 * dx));
        ctx!.lineTo(tx, ty);
        ctx!.lineTo(tx - head * (dx + 0.6 * dy), ty - head * (dy - 0.6 * dx));
      });
      ctx!.lineCap = "round";
      ctx!.lineJoin = "round";
      ctx!.lineWidth = 4;
      ctx!.strokeStyle = PAPER;
      ctx!.stroke();
      ctx!.lineWidth = 1.8;
      ctx!.strokeStyle = COLD;
      ctx!.stroke();
    }

    // Vertex handles.
    const partner = picked === null ? undefined : lock()?.[picked];
    shown.forEach((pt, idx) => {
      if (idx === picked || idx === partner) return;
      const [sx, sy] = toScreen(pt, m);
      ctx!.beginPath();
      ctx!.arc(sx, sy, idx === hoveredCorner ? HANDLE_R + 1.5 : HANDLE_R, 0, 2 * Math.PI);
      ctx!.fillStyle = hinted && largest > 0 ? shade(sizes[idx] / largest) : PAPER;
      ctx!.fill();
      ctx!.lineWidth = 1.5;
      ctx!.strokeStyle = INK;
      ctx!.stroke();
    });

    for (const idx of [partner, picked]) {
      if (idx === undefined || idx === null || idx >= shown.length) continue;
      const [sx, sy] = toScreen(shown[idx], m);
      ctx!.beginPath();
      ctx!.arc(sx, sy, HANDLE_PICKED_R, 0, 2 * Math.PI);
      ctx!.fillStyle = idx === picked ? PICKED : PAPER;
      ctx!.fill();
      ctx!.lineWidth = 2.2;
      ctx!.strokeStyle = PICKED;
      ctx!.stroke();
    }

    // Live coordinate callout while dragging a vertex.
    if (drag) {
      const pt = shown[drag.index];
      const [sx, sy] = toScreen(pt, m);
      const text = `${pt[0].toFixed(3)}, ${pt[1].toFixed(3)}`;
      ctx!.font = "600 12px ui-monospace, Consolas, monospace";
      const tw = ctx!.measureText(text).width + 12;
      const bx = Math.min(width - tw - 8, Math.max(8, sx + 12));
      const by = Math.max(8, sy - 30);
      ctx!.fillStyle = "rgba(20,22,25,0.92)";
      ctx!.fillRect(bx, by, tw, 22);
      ctx!.fillStyle = PAPER;
      ctx!.textAlign = "left";
      ctx!.textBaseline = "middle";
      ctx!.fillText(text, bx + 6, by + 11);
    }

    ctx!.restore();
  }

  // ---- Hit testing & pointer interaction.
  function pointerPos(event: PointerEvent): Point {
    const rect = canvas.getBoundingClientRect();
    return [event.clientX - rect.left, event.clientY - rect.top];
  }

  function hitCorner(sx: number, sy: number, reach: number, m = viewMetrics()): number | null {
    const shown = activeOutline();
    let best: number | null = null, bestDist = reach;
    for (let k = 0; k < shown.length; k++) {
      const [cx, cy] = toScreen(shown[k], m);
      const d = Math.hypot(sx - cx, sy - cy);
      if (d <= bestDist) {
        best = k;
        bestDist = d;
      }
    }
    return best;
  }

  function hitEdge(sx: number, sy: number, reach: number, m = viewMetrics()): number | null {
    const shown = activeOutline();
    let best: number | null = null, bestDist = reach;
    for (let k = 0; k < shown.length; k++) {
      const [ax, ay] = toScreen(shown[k], m);
      const [bx, by] = toScreen(shown[(k + 1) % shown.length], m);
      const d = pointToSegmentDistance(sx, sy, ax, ay, bx, by);
      if (d <= bestDist) {
        best = k;
        bestDist = d;
      }
    }
    return best;
  }

  function tryMove(index: number, raw: Point, before: Point[], useSnap: boolean): void {
    const m = viewMetrics();
    let target: Point = [round3(raw[0]) + 0, round3(raw[1]) + 0];
    snapped = null;
    if (useSnap) {
      const s = snapPoint(target, gridStep(m.scale), SNAP_PIXELS / m.scale);
      target = s.point;
      if (s.x !== null || s.y !== null || s.circle) snapped = s;
    }
    const clamped = clampToBox(target, config);
    const candidate = moveCorner(before, index, clamped.point, lock());
    const problem = moveProblem(before, candidate);
    if (problem) {
      say.textContent = problem;
      return;
    }
    say.textContent = clamped.held ? "Held at the build box." : "";
    outline = candidate;
    queueGuess();
    syncPoint();
    paint();
  }

  canvas.addEventListener("pointerdown", event => {
    const [sx, sy] = pointerPos(event);
    const m = viewMetrics();
    const reach = REACH[event.pointerType as keyof typeof REACH] ?? REACH.mouse;
    canvas.focus({ preventScroll: true });

    if (event.pointerType === "touch") {
      activeTouches.set(event.pointerId, [sx, sy]);
      if (activeTouches.size === 2) {
        if (drag) {
          outline = drag.before;
          drag = null;
          snapped = null;
          updateGuessNow();
          syncPoint(true);
        }
        pan = null;
        const pts = [...activeTouches.values()];
        const dist = Math.max(12, Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]));
        const midX = (pts[0][0] + pts[1][0]) / 2;
        const midY = (pts[0][1] + pts[1][1]) / 2;
        pinch = {
          dist,
          midX,
          midY,
          zoom,
          baseScale: Math.min(m.width / boxWidth, m.height / boxHeight),
          cx: camX,
          cy: camY,
        };
        paint();
        return;
      }
      if (activeTouches.size > 2) return;
    }
    if (drag || pan) return;

    // Middle mouse or Alt+drag pans the canvas.
    if (event.button === 1 || event.altKey) {
      pan = { pointer: event.pointerId, startX: sx, startY: sy, cx: camX, cy: camY };
      tryCapture(canvas, event.pointerId);
      canvas.style.cursor = "grabbing";
      return;
    }

    const corner = hitCorner(sx, sy, reach, m);
    if (corner !== null) {
      picked = corner;
      hoveredEdge = null;
      const before = cloneOutline(outline);
      const [tx, ty] = toTunnel(sx, sy, m);
      drag = { index: corner, before, pointer: event.pointerId, offset: [outline[corner][0] - tx, outline[corner][1] - ty] };
      tryCapture(canvas, event.pointerId);
      say.textContent = "";
      syncPoint(true);
      paint();
      return;
    }

    // Pressing near an edge inserts a new point right there and starts dragging it.
    const edgeReach = event.pointerType === "touch" ? 16 : 10;
    const edge = hitEdge(sx, sy, edgeReach, m);
    if (edge !== null) {
      const result = insertCorner(outline, edge, lock(), config.maxVertices);
      if ("error" in result) {
        say.textContent = result.error;
        return;
      }
      picked = result.picked;
      hoveredEdge = null;
      say.textContent = "Added point. Drag to refine.";
      pushSnapshot(result.outline);
      const before = cloneOutline(outline);
      const [tx, ty] = toTunnel(sx, sy, m);
      drag = { index: picked, before, pointer: event.pointerId, offset: [outline[picked][0] - tx, outline[picked][1] - ty] };
      tryCapture(canvas, event.pointerId);
      return;
    }

    // Drag empty space pans the view.
    pan = { pointer: event.pointerId, startX: sx, startY: sy, cx: camX, cy: camY };
    tryCapture(canvas, event.pointerId);
    canvas.style.cursor = "grabbing";
  });

  canvas.addEventListener("pointermove", event => {
    const [sx, sy] = pointerPos(event);
    const m = viewMetrics();
    if (event.pointerType === "touch" && activeTouches.has(event.pointerId)) {
      activeTouches.set(event.pointerId, [sx, sy]);
      if (pinch && activeTouches.size === 2) {
        const pts = [...activeTouches.values()];
        const dist = Math.max(12, Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]));
        const midX = (pts[0][0] + pts[1][0]) / 2;
        const midY = (pts[0][1] + pts[1][1]) / 2;
        zoom = Math.max(0.85, Math.min(8, pinch.zoom * (dist / pinch.dist)));
        const m2 = viewMetrics();
        const prevScale = pinch.baseScale * pinch.zoom;
        const anchorX = pinch.cx + (pinch.midX - m.width / 2) / prevScale;
        const anchorY = pinch.cy - (pinch.midY - m.height / 2) / prevScale;
        camX = anchorX - (midX - m2.width / 2) / m2.scale;
        camY = anchorY + (midY - m2.height / 2) / m2.scale;
        syncUi();
        paint();
        return;
      }
    }
    if (pan && pan.pointer === event.pointerId) {
      camX = pan.cx - (sx - pan.startX) / m.scale;
      camY = pan.cy + (sy - pan.startY) / m.scale;
      paint();
      return;
    }
    if (drag && drag.pointer === event.pointerId) {
      const [tx, ty] = toTunnel(sx, sy, m);
      const useSnap = snapBox.checked || event.ctrlKey || event.metaKey;
      tryMove(drag.index, [tx + drag.offset[0], ty + drag.offset[1]], drag.before, useSnap);
      return;
    }
    const corner = hitCorner(sx, sy, REACH.mouse, m);
    const edge = corner === null ? hitEdge(sx, sy, 10, m) : null;
    if (corner !== hoveredCorner || edge !== hoveredEdge) {
      hoveredCorner = corner;
      hoveredEdge = edge;
      canvas.style.cursor = corner !== null ? "grab" : edge !== null ? "copy" : "default";
      paint();
    }
  });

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
      canvas.style.cursor = "default";
      if (!cancelled && typeof canvas.hasPointerCapture === "function" && canvas.hasPointerCapture(event.pointerId)) {
        try { canvas.releasePointerCapture(event.pointerId); } catch { /* capture already released */ }
      }
      return;
    }
    if (drag && drag.pointer === event.pointerId) {
      const currentDrag = drag;
      drag = null;
      snapped = null;
      if (!cancelled && typeof canvas.hasPointerCapture === "function" && canvas.hasPointerCapture(event.pointerId)) {
        try { canvas.releasePointerCapture(event.pointerId); } catch { /* capture already released */ }
      }
      if (cancelled) {
        outline = currentDrag.before;
        say.textContent = "";
        updateGuessNow();
        syncPoint(true);
        paint();
        return;
      }
      if (!sameCorners(currentDrag.before, outline)) {
        pushSnapshot(outline);
      } else {
        paint();
      }
    }
  }
  canvas.addEventListener("pointerup", event => finishPointer(event, false));
  canvas.addEventListener("pointercancel", event => finishPointer(event, true));
  canvas.addEventListener("lostpointercapture", event => finishPointer(event, true));

  // Mouse wheel zoom toward pointer.
  canvas.addEventListener("wheel", event => {
    event.preventDefault();
    const m = viewMetrics();
    const rect = canvas.getBoundingClientRect();
    const sx = event.clientX - rect.left;
    const sy = event.clientY - rect.top;
    const [wx, wy] = toTunnel(sx, sy, m);
    const factor = event.deltaY < 0 ? 1.18 : 1 / 1.18;
    zoom = Math.max(0.85, Math.min(8, zoom * factor));
    const m2 = viewMetrics();
    camX = wx - (sx - m2.width / 2) / m2.scale;
    camY = wy + (sy - m2.height / 2) / m2.scale;
    syncUi();
    paint();
  }, { passive: false });

  // ---- Keyboard controls inside the outline editor.
  dialog.addEventListener("keydown", event => {
    const inField = event.target instanceof HTMLTextAreaElement
      || (event.target instanceof HTMLInputElement && event.target.type !== "checkbox" && event.target.type !== "range");
    if ((event.ctrlKey || event.metaKey) && !inField) {
      const k = event.key.toLowerCase();
      if (k === "z" || k === "y") {
        event.preventDefault();
        if (k === "y" || event.shiftKey) doRedo();
        else doUndo();
        return;
      }
    }
    if (event.key === "Escape" && drag) {
      event.preventDefault();
      outline = drag.before;
      drag = null;
      snapped = null;
      say.textContent = "";
      updateGuessNow();
      syncPoint(true);
      paint();
      return;
    }
    if (inField) return;
    if (event.key === "Tab" && event.target === canvas) {
      event.preventDefault();
      const n = outline.length;
      picked = picked === null ? (event.shiftKey ? n - 1 : 0) : (picked + (event.shiftKey ? n - 1 : 1)) % n;
      syncPoint(true);
      paint();
      return;
    }
    if ((event.key === "Delete" || event.key === "Backspace") && picked !== null) {
      event.preventDefault();
      doDeletePoint();
      return;
    }
    const arrow = ARROWS[event.key];
    if (arrow && picked !== null) {
      event.preventDefault();
      const size: StepSize = event.shiftKey ? "coarse" : event.altKey ? "fine" : "plain";
      const cur = outline[picked];
      const nextPt: Point = [nudged(cur[0], arrow[0], size), nudged(cur[1], arrow[1], size)];
      const clamped = clampToBox(nextPt, config);
      const candidate = moveCorner(outline, picked, clamped.point, lock());
      const problem = moveProblem(outline, candidate);
      if (problem) {
        say.textContent = problem;
        return;
      }
      say.textContent = clamped.held ? "Held at the build box." : "";
      pushSnapshot(candidate);
    }
  });

  // ---- Numeric coordinate inputs.
  function typed(field: HTMLInputElement): void {
    if (picked === null) return;
    const value = Number(field.value);
    if (field.value.trim() === "" || !Number.isFinite(value)) {
      say.textContent = "That is not a number.";
      syncPoint(true);
      return;
    }
    const cur = outline[picked];
    let to: Point;
    if (field === fields.x) to = [round3(value) + 0, cur[1]];
    else if (field === fields.y) to = [cur[0], round3(value) + 0];
    else {
      const { r, theta } = toPolar(cur);
      to = field === fields.r ? fromPolar(Math.max(0, value), theta) : fromPolar(r, value);
    }
    const clamped = clampToBox(to, config);
    const candidate = moveCorner(outline, picked, clamped.point, lock());
    const problem = moveProblem(outline, candidate);
    if (problem) {
      say.textContent = problem;
      syncPoint(true);
      return;
    }
    say.textContent = clamped.held ? "Held at the build box." : "";
    pushSnapshot(candidate);
  }
  for (const field of Object.values(fields)) {
    field.addEventListener("change", () => typed(field));
  }

  // ---- Toolbar buttons.
  function doUndo(): void {
    if (cursor <= 0) return;
    cursor--;
    outline = cloneOutline(stack[cursor].outline);
    designName = stack[cursor].name;
    hoveredCorner = null;
    hoveredEdge = null;
    syncSymmetry(false);
    say.textContent = "";
    updateGuessNow();
    requestHint();
    syncUi();
    paint();
  }
  function doRedo(): void {
    if (cursor >= stack.length - 1) return;
    cursor++;
    outline = cloneOutline(stack[cursor].outline);
    designName = stack[cursor].name;
    hoveredCorner = null;
    hoveredEdge = null;
    syncSymmetry(false);
    say.textContent = "";
    updateGuessNow();
    requestHint();
    syncUi();
    paint();
  }
  function doAddPoint(): void {
    const edge = picked ?? 0;
    const result = insertCorner(outline, edge, lock(), config.maxVertices);
    if ("error" in result) {
      say.textContent = result.error;
      return;
    }
    picked = result.picked;
    say.textContent = "";
    pushSnapshot(result.outline);
  }
  function doDeletePoint(): void {
    if (picked === null) return;
    const result = removeCorner(outline, picked, lock());
    if ("error" in result) {
      say.textContent = result.error;
      return;
    }
    picked = result.picked;
    say.textContent = "";
    pushSnapshot(result.outline);
  }

  undoButton.addEventListener("click", doUndo);
  redoButton.addEventListener("click", doRedo);
  addButton.addEventListener("click", doAddPoint);
  deleteButton.addEventListener("click", doDeletePoint);
  smoothButton.addEventListener("click", () => {
    const result = smoothOutline(outline, config, lock(), 0.28);
    if (!result.changed) {
      say.textContent = "Already smooth within the cargo and box rules.";
      return;
    }
    say.textContent = "Smoothed outline.";
    pushSnapshot(result.outline);
  });
  resetButton.addEventListener("click", () => {
    picked = null;
    say.textContent = "Reset to the shape you opened with.";
    pushSnapshot(openingOutline, openingName);
  });
  bareButton.addEventListener("click", () => {
    picked = null;
    say.textContent = "Reset to a 16-point ring around the bare cargo.";
    pushSnapshot(cargoOutline(START_CORNERS), null);
  });
  zoomInButton.addEventListener("click", () => {
    zoom = Math.min(8, zoom * 1.4);
    syncUi();
    paint();
  });
  zoomOutButton.addEventListener("click", () => {
    zoom = Math.max(0.85, zoom / 1.4);
    syncUi();
    paint();
  });
  zoomFitButton.addEventListener("click", () => {
    zoom = 1;
    camX = boxCenterX;
    camY = 0;
    syncUi();
    paint();
  });
  mirrorBox.addEventListener("change", () => {
    mirrorWanted = mirrorBox.checked;
    requestHint();
    syncPoint();
    paint();
  });
  pushBox.addEventListener("change", () => {
    requestHint();
    syncPoint();
    paint();
  });

  // ---- Import, paste, drag-and-drop & export.
  function setPasteOpen(open: boolean): void {
    pasteBox.hidden = !open;
    pasteToggleButton.setAttribute("aria-expanded", String(open));
    if (open) {
      pasteText.focus({ preventScroll: true });
    }
  }

  function applyImported(result: ParseDesignResult): boolean {
    if (!result.ok) {
      say.textContent = result.error;
      return false;
    }
    const nextName = result.design.name ?? designName;
    zoom = 1;
    camX = boxCenterX;
    camY = 0;
    picked = 0;
    hoveredCorner = null;
    hoveredEdge = null;
    pushSnapshot(result.design.points, nextName);
    const labelPart = result.design.name ? result.design.name + " " : "";
    say.textContent = `Imported ${labelPart}(${result.design.points.length} points).`;
    return true;
  }

  async function importFile(file: File): Promise<void> {
    const token = ++importToken;
    const result = await readDesignFile(file, config);
    if (token !== importToken || !dialog.open) return;
    applyImported(result);
  }

  importButton.addEventListener("click", () => importFileInput.click());
  importFileInput.addEventListener("change", () => {
    const file = importFileInput.files?.[0];
    importFileInput.value = "";
    if (!file) return;
    void importFile(file);
  });

  pasteToggleButton.addEventListener("click", () => setPasteOpen(Boolean(pasteBox.hidden)));
  pasteCancelButton.addEventListener("click", () => setPasteOpen(false));
  pasteLoadButton.addEventListener("click", () => {
    importToken++;
    if (applyImported(parseDesign(pasteText.value, config))) {
      pasteText.value = "";
      setPasteOpen(false);
    }
  });

  exportJsonButton.addEventListener("click", () => {
    const current = activeOutline();
    const content = serializeDesignJson(current, { name: designName, schoolGuess: guessed });
    downloadTextFile(exportFileName(designName, "json"), content, "application/json;charset=utf-8");
    say.textContent = `Exported ${exportFileName(designName, "json")}.`;
  });

  exportCsvButton.addEventListener("click", () => {
    const current = activeOutline();
    const content = serializeDesignCsv(current, designName);
    downloadTextFile(exportFileName(designName, "csv"), content, "text/csv;charset=utf-8");
    say.textContent = `Exported ${exportFileName(designName, "csv")}.`;
  });

  copyJsonButton.addEventListener("click", () => {
    const json = JSON.stringify(activeOutline());
    navigator.clipboard.writeText(json).then(
      () => {
        copyJsonButton.textContent = "Copied";
        say.textContent = "Copied raw JSON coordinates to clipboard.";
        setTimeout(() => { copyJsonButton.textContent = "Copy JSON"; }, 1600);
      },
      () => { say.textContent = "Could not copy to clipboard."; },
    );
  });

  canvasWrap.addEventListener("dragover", event => {
    if (!event.dataTransfer?.types.includes("Files")) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    canvasWrap.classList.add("drop-active");
  });
  canvasWrap.addEventListener("dragleave", event => {
    if (!canvasWrap.contains(event.relatedTarget as Node | null)) {
      canvasWrap.classList.remove("drop-active");
    }
  });
  canvasWrap.addEventListener("drop", event => {
    event.preventDefault();
    canvasWrap.classList.remove("drop-active");
    const file = event.dataTransfer?.files?.[0];
    if (!file) return;
    void importFile(file);
  });

  function close(): void {
    importToken++;
    drag = null;
    pan = null;
    snapped = null;
    foilPreview = null;
    setPasteOpen(false);
    canvasWrap.classList.remove("drop-active");
    if (dialog.open) dialog.close();
  }
  closeButton.addEventListener("click", close);
  cancelButton.addEventListener("click", close);
  applyButton.addEventListener("click", () => {
    const finalOutline = cloneOutline(activeOutline());
    const finalName = designName;
    close();
    hooks.apply(finalOutline, "edited outline", finalName);
  });

  const resizeObserver = new ResizeObserver(() => paint());
  resizeObserver.observe(canvas);

  return {
    open(initial, best, name = null) {
      importToken++;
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
      drag = null;
      pan = null;
      snapped = null;
      zoom = 1;
      camX = boxCenterX;
      camY = 0;
      say.textContent = "";
      pasteText.value = "";
      setPasteOpen(false);
      copyJsonButton.textContent = "Copy JSON";
      syncSymmetry(true);
      updateGuessNow();
      syncUi();
      dialog.showModal();
      canvas.focus({ preventScroll: true });
      requestHint();
      requestAnimationFrame(() => paint());
    },
    close,
    isOpen: () => dialog.open,
  };
}
