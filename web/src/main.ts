import {
  buildLlmChallengePrompt, focusOn, funPreset, identityCamera, panBy, rescaleCamera, zoomAt, type Camera,
} from "./camera.ts";
import { isUnlocked, renderBoard, unlockSummary, type BoardFilter, type Entry } from "./board.ts";
import { askDesk, DESK_PAGE, placeOf, readShapeLink, shapeLink, type Rung } from "./challenge.ts";
import challenge from "./data/challenge.json";
import exam from "./data/exam.json";
import { attachPen, type ToolMode } from "./draw.ts";
import type { Shape } from "./edit.ts";
import { downloadTextFile, exportFileName, readDesignFile, serializeDesignJson, type ParseDesignResult } from "./io.ts";
import { attachPanel } from "./panel.ts";
import { TUNNEL } from "./tunnel/config.ts";
import { makeCpuTunnel } from "./tunnel/cpu.ts";
import { makeGpuTunnel } from "./tunnel/gpu.ts";
import { cellAt, type Field, type FlowSample } from "./tunnel/probe.ts";
import { startLanguage } from "./i18n.ts";
import { guess, picture, readGuesser, type Guesser } from "./school.ts";
import {
  buildLeaderboardIssueUrl, buildShareData, buildSharePost, buildShareUrls, canvasToPngBlob,
  highlightBeatenNames, renderShareCard, SITE_URL, type ShareResultData,
} from "./share.ts";
import { attachDrafter } from "./drafter.ts";
import { registerOfflineWorker, wireInstallButton } from "./pwa.ts";
import type { Outline, Point, Score, Tunnel } from "./tunnel/types.ts";
import { context2d, makeCpuFlowPainter, makeProjection, paintOverlay } from "./view.ts";

// German or English, before anything is written into the page (see i18n.ts).
startLanguage();

interface Backend {
  tunnel: Tunnel;
  /** Paints the flow that lies under the overlay. */
  paintFlow(field: Field): void;
  /** The flow at cell (i, j), for the probe. */
  sample(i: number, j: number): Promise<FlowSample>;
  /** The closing sentence of the note: where the flow is computed. */
  computedOn: string;
}

function byId<T extends HTMLElement>(id: string, kind: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof kind)) throw new Error(`index.html has no #${id} of the expected kind.`);
  return element;
}

const stageBox = byId("stage", HTMLElement);
const stageViewport = byId("stage-viewport", HTMLElement);
const stagePlane = byId("stage-plane", HTMLElement);
const stageHint = byId("stage-hint", HTMLElement);
const modeButtons: Record<ToolMode, HTMLButtonElement> = {
  draw: byId("mode-draw", HTMLButtonElement),
  mirror: byId("mode-mirror", HTMLButtonElement),
  move: byId("mode-move", HTMLButtonElement),
  pan: byId("mode-pan", HTMLButtonElement),
};
const zoomOutButton = byId("zoom-out", HTMLButtonElement);
const zoomFocusButton = byId("zoom-focus", HTMLButtonElement);
const zoomFitButton = byId("zoom-fit", HTMLButtonElement);
const zoomInButton = byId("zoom-in", HTMLButtonElement);
const zoomLabel = byId("zoom-label", HTMLElement);
const barUndoButton = byId("bar-undo", HTMLButtonElement);
const barRedoButton = byId("bar-redo", HTMLButtonElement);
const barSmoothButton = byId("bar-smooth", HTMLButtonElement);
const moreToggleButton = byId("more-toggle", HTMLButtonElement);
const stageBarExtra = byId("stage-bar-extra", HTMLElement);
const moreToolsDetails = byId("more-tools", HTMLDetailsElement);
const hudPlayerNameInput = byId("hud-player-name", HTMLInputElement);
const hudPostXLink = byId("hud-post-x", HTMLAnchorElement);
const hudCopyLinkButton = byId("hud-copy-link", HTMLButtonElement);
const hudSubmitBoardButton = byId("hud-submit-board", HTMLButtonElement);
const startWallButton = byId("start-wall", HTMLButtonElement);
const startReverseButton = byId("start-reverse", HTMLButtonElement);
const startRandomButton = byId("start-random", HTMLButtonElement);
const attemptLine = byId("attempt-line", HTMLElement);
const nextTargetBar = byId("next-target-bar", HTMLElement);
const nextTargetFill = byId("next-target-fill", HTMLElement);
const nextTargetLine = byId("next-target-line", HTMLElement);
const engageFocusButton = byId("engage-focus", HTMLButtonElement);
const copyLlmPromptButton = byId("copy-llm-prompt", HTMLButtonElement);
const llmPromptSay = byId("llm-prompt-say", HTMLElement);
const designDetails = byId("design", HTMLDetailsElement);
const openDrafterButton = byId("open-drafter", HTMLButtonElement);
const installAppButton = byId("install-app", HTMLButtonElement);
const viewCanvas = byId("view", HTMLCanvasElement);
const flowCanvas = byId("flow", HTMLCanvasElement);
const progressBar = byId("prog", HTMLElement);
const shapeLabel = byId("who", HTMLElement);
const dragNumber = byId("drag", HTMLElement);
const statusLine = byId("status", HTMLElement);
const dragSplit = byId("drag-split", HTMLElement);
const splitPressureBar = byId("split-pressure-bar", HTMLElement);
const splitFrictionBar = byId("split-friction-bar", HTMLElement);
const splitText = byId("split-text", HTMLElement);
const hudVerdict = byId("hud-verdict", HTMLElement);
const hudRankLine = byId("hud-rank", HTMLElement);
const hudShareButton = byId("hud-share", HTMLButtonElement);
const hudCopyCardButton = byId("hud-copy-card", HTMLButtonElement);
const hudDownloadCardButton = byId("hud-download-card", HTMLButtonElement);
const hudShareSay = byId("hud-share-say", HTMLElement);
const unlockStatusLine = byId("unlock-status", HTMLElement);
const beatenSummaryLine = byId("beaten-summary", HTMLElement);
const importButton = byId("import-design", HTMLButtonElement);
const exportButton = byId("export-design", HTMLButtonElement);
const importFileInput = byId("import-file", HTMLInputElement);
const fileSay = byId("file-say", HTMLElement);
const copyButton = byId("copy", HTMLButtonElement);
const boardFilters = byId("board-filters", HTMLElement);
const boardBody = byId("board", HTMLElement);
const boardFoot = byId("board-foot", HTMLElement);
const guessLine = byId("guess", HTMLElement);
const practiceLine = byId("rank-practice", HTMLElement);
const officialLine = byId("rank-official", HTMLElement);
const officialButton = byId("official", HTMLButtonElement);
const shareButton = byId("share", HTMLButtonElement);
const submitBoardButton = byId("submit-board", HTMLButtonElement);
const shareDialog = byId("share-dialog", HTMLDialogElement);
const shareCloseButton = byId("share-close", HTMLButtonElement);
const shareCardCanvas = byId("share-card", HTMLCanvasElement);
const shareNameInput = byId("share-name", HTMLInputElement);
const shareNativeButton = byId("share-native", HTMLButtonElement);
const shareDownloadButton = byId("share-download", HTMLButtonElement);
const shareCopyImageButton = byId("share-copy-image", HTMLButtonElement);
const shareCopyTextButton = byId("share-copy-text", HTMLButtonElement);
const shareCopyLinkButton = byId("share-copy-link", HTMLButtonElement);
const shareSay = byId("share-say", HTMLElement);
const shareTextArea = byId("share-text", HTMLTextAreaElement);
const shareLinks = {
  x: byId("share-x", HTMLAnchorElement),
  bluesky: byId("share-bluesky", HTMLAnchorElement),
  linkedin: byId("share-linkedin", HTMLAnchorElement),
  threads: byId("share-threads", HTMLAnchorElement),
  reddit: byId("share-reddit", HTMLAnchorElement),
  hackernews: byId("share-hn", HTMLAnchorElement),
  whatsapp: byId("share-whatsapp", HTMLAnchorElement),
  telegram: byId("share-telegram", HTMLAnchorElement),
  email: byId("share-email", HTMLAnchorElement),
  leaderboardIssue: byId("share-submit-board", HTMLAnchorElement),
};
const fieldKey = byId("field-key", HTMLElement);
const probeLine = byId("probe", HTMLElement);
const fieldInputs: Record<Field, HTMLInputElement> = {
  swirl: byId("field-swirl", HTMLInputElement),
  speed: byId("field-speed", HTMLInputElement),
  pressure: byId("field-pressure", HTMLInputElement),
};

wireInstallButton(installAppButton);
registerOfflineWorker();

const ctx = context2d(viewCanvas);
const projection = makeProjection(viewCanvas, TUNNEL);

// JSON gives the points as arrays of numbers. An outline wants pairs.
const entries: Entry[] = exam.entries.map(entry => ({
  ...entry,
  points: entry.points && entry.points.map(([x, y]) => [x, y] as const),
}));
const bare = bareCargo(entries);

/** The entry of the cargo alone: every drag on the page is compared with it. */
function bareCargo(all: readonly Entry[]): Entry {
  const entry = all.find(candidate => candidate.id === "cargo");
  if (!entry) throw new Error("exam.json has no entry for the bare cargo.");
  return entry;
}

// Two ladders, one per judge, never mixed. The practice ladder holds the drag of each designer's typical
// shape in this page's tunnel, the same run the visitor's shape gets. The official ladder holds each
// designer's median official drag on the exam board (scripts/challenge_board.py writes it from results/).
// The blind search stays on both: it is a designer of the board, though not an AI.
const NOT_AI = new Set(["random-search"]);
const nameOf = new Map(entries.map(entry => [entry.id, entry.name]));
const practiceLadder: Rung[] = entries.filter(entry => entry !== bare)
  .map(entry => ({ name: entry.name, drag: entry.drag }));
const officialLadder: Rung[] = challenge.designers.map(row => {
  const name = nameOf.get(row.id);
  if (!name) throw new Error("exam.json has no name for " + row.id + " of challenge.json.");
  return { name, drag: row.median };
});
const bestAi = challenge.designers.find(row => !NOT_AI.has(row.id));
if (!bestAi) throw new Error("challenge.json has no AI designer.");
const searchTries = challenge.search.tries.toLocaleString("en");

byId("to-beat", HTMLElement).textContent = "Draw a body around the cargo. The AI to beat is the row “"
  + nameOf.get(bestAi.id) + "”, with a median official drag of " + bestAi.median.toFixed(3) + " over "
  + bestAi.scored + " attempts. Below that lies the long search: " + challenge.search.official.toFixed(3)
  + " after " + searchTries + " tunnel runs of an optimiser. The bare cargo is "
  + challenge.bare.official.toFixed(3) + ".";

/** "place 7 of 31, just behind Claude Opus (1.130)" */
function placeText(drag: number, ladder: readonly Rung[]): string {
  const { place, of, ahead } = placeOf(drag, ladder);
  const behind = ahead
    ? ", just behind " + ahead.name + " (" + ahead.drag.toFixed(3) + ")"
    : ", ahead of every designer";
  return "place " + place + " of " + of + behind;
}

/** The graphics card if the browser has WebGPU, the processor otherwise or when the address says "?cpu". */
async function openBackend(): Promise<Backend> {
  const forceCpu = new URLSearchParams(location.search).has("cpu");
  // A graphics card that fails during set-up is treated like one that is not there.
  const gpu = forceCpu ? null : await makeGpuTunnel(TUNNEL, flowCanvas).catch(() => null);
  if (gpu) {
    flowCanvas.hidden = false;
    return {
      tunnel: gpu,
      // The graphics card draws on its own canvas underneath. This one only carries the overlay.
      paintFlow: field => {
        gpu.render(field);
        ctx.clearRect(0, 0, viewCanvas.width, viewCanvas.height);
      },
      sample: gpu.sample,
      computedOn: " The flow is computed on your graphics card (WebGPU).",
    };
  }
  const cpu = makeCpuTunnel(TUNNEL);
  return {
    tunnel: cpu,
    paintFlow: makeCpuFlowPainter(cpu, ctx, TUNNEL),
    sample: (i, j) => Promise.resolve(cpu.sample(i, j)),
    computedOn: " Your browser has no WebGPU, so the flow is computed on the processor and takes about a minute per shape.",
  };
}

const { tunnel, paintFlow, sample, computedOn } = await openBackend();

// The school's drag guesser (school/train_guesser.py). The page works without it if the file does not come,
// and does not wait for it longer than a few seconds: the tunnel must not hang on a stalled download.
// An AbortController and a timer, which every browser with top-level await has; AbortSignal.timeout is newer.
const GUESSER_WAIT_MS = 5000;
async function loadGuesser(): Promise<{ model: Guesser; weights: Float32Array } | null> {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), GUESSER_WAIT_MS);
  try {
    const response = await fetch("./school/guesser.bin", { signal: stop.signal });
    if (!response.ok) return null;
    const weights = new Float32Array(await response.arrayBuffer());
    return { model: readGuesser(weights), weights };
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}
const school = await loadGuesser();
const guesser = school?.model ?? null;
let guessed: number | null = null;

// The Design panel edits the shape on show. A finished move goes into the tunnel as the visitor's shape and
// onto the board when it is measured, as a shape drawn with the pen does.
const panel = attachPanel(viewCanvas, projection, TUNNEL, tunnel, guesser, school?.weights ?? null, {
  commit: step => {
    dismissHint();
    activeEntryId = null;
    load(step.outline, step.name);
    awaitRow(step);
    showBoard();
  },
  restore: step => {
    dismissHint();
    if (step.outline === null) {
      activeEntryId = bare.id;
    } else if (yours && step.outline === yours.points) {
      activeEntryId = yours.id;
    } else {
      activeEntryId = entries.find(entry => entry.points === step.outline)?.id ?? null;
    }
    load(step.outline, step.name);
    awaitRow(step);
    showBoard();
  },
  onHistoryChange: ({ canUndo, canRedo }) => {
    barUndoButton.disabled = !canUndo;
    barRedoButton.disabled = !canRedo;
  },
});

let shape: Outline | null = null;
let label = "Bare cargo";
let yours: Entry | null = null;
let activeEntryId: string | null = bare.id;
let boardExpanded = false;
let boardFilter: BoardFilter = "all";
// True while a shape the visitor has just drawn, or opened from a link, is being measured: its final drag
// goes on the board under this name.
let awaitingResult = false;
let awaitingOwn = false;
let yoursName = "You";
let yoursScoreDetails: { pressureDrag: number; frictionDrag: number; liftSwing: number } | null = null;
const UNLOCK_STORAGE_KEY = "tunnel-taught:best-own-drag";
const PLAYER_NAME_KEY = "tunnel-taught:player-name";
const BEST_RECORD_KEY = "tunnel-taught:best-own-record";
const ATTEMPTS_KEY = "tunnel-taught:attempts";
const LAST_OWN_DRAG_KEY = "tunnel-taught:last-own-drag";

interface SavedRecord {
  outline: Point[];
  drag: number;
  pressureDrag?: number;
  frictionDrag?: number;
  liftSwing?: number;
  official?: { drag: number; spread: number } | null;
}

function readPlayerName(): string {
  try {
    return (localStorage.getItem(PLAYER_NAME_KEY) ?? "").trim().slice(0, 32);
  } catch {
    return "";
  }
}
function savePlayerName(name: string): void {
  try {
    localStorage.setItem(PLAYER_NAME_KEY, name.trim().slice(0, 32));
  } catch {
    // Ignore storage quota / privacy mode errors.
  }
}
function readBestOwnDrag(): number | null {
  try {
    const raw = localStorage.getItem(UNLOCK_STORAGE_KEY);
    if (!raw) return null;
    const value = Number(raw);
    return Number.isFinite(value) && value > 0 ? value : null;
  } catch {
    return null;
  }
}
function saveBestOwnDrag(drag: number): void {
  try {
    localStorage.setItem(UNLOCK_STORAGE_KEY, String(drag));
  } catch {
    // Private browsing or blocked storage: unlocks still persist for the current session.
  }
}
function readSavedRecord(): SavedRecord | null {
  try {
    const raw = localStorage.getItem(BEST_RECORD_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SavedRecord>;
    if (
      !parsed || typeof parsed.drag !== "number" || !Number.isFinite(parsed.drag) || parsed.drag <= 0
      || !Array.isArray(parsed.outline) || parsed.outline.length < 3 || parsed.outline.length > TUNNEL.maxVertices
    ) return null;
    const pts: Point[] = [];
    for (const p of parsed.outline) {
      if (!Array.isArray(p) || p.length !== 2 || typeof p[0] !== "number" || typeof p[1] !== "number") return null;
      if (!Number.isFinite(p[0]) || !Number.isFinite(p[1])) return null;
      pts.push([p[0], p[1]]);
    }
    return {
      outline: pts,
      drag: parsed.drag,
      pressureDrag: typeof parsed.pressureDrag === "number" ? parsed.pressureDrag : undefined,
      frictionDrag: typeof parsed.frictionDrag === "number" ? parsed.frictionDrag : undefined,
      liftSwing: typeof parsed.liftSwing === "number" ? parsed.liftSwing : undefined,
      official: parsed.official && typeof parsed.official.drag === "number" && typeof parsed.official.spread === "number"
        ? { drag: parsed.official.drag, spread: parsed.official.spread }
        : null,
    };
  } catch {
    return null;
  }
}
function saveBestRecord(record: SavedRecord): void {
  try {
    localStorage.setItem(BEST_RECORD_KEY, JSON.stringify(record));
  } catch {
    // Ignore storage errors.
  }
}

function readNumberKey(key: string): number | null {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return null;
    const value = Number(raw);
    return Number.isFinite(value) && value >= 0 ? value : null;
  } catch {
    return null;
  }
}
function saveNumberKey(key: string, value: number): void {
  try {
    localStorage.setItem(key, String(value));
  } catch {
    // Ignore storage errors.
  }
}

let playerName = readPlayerName();
let bestOwnDrag: number | null = readBestOwnDrag();
let attemptCount = Math.floor(readNumberKey(ATTEMPTS_KEY) ?? 0);
let lastOwnDrag: number | null = readNumberKey(LAST_OWN_DRAG_KEY);
let lastDeltaMessage = "";
const savedBest = readSavedRecord();
if (savedBest) {
  if (bestOwnDrag === null || savedBest.drag < bestOwnDrag) bestOwnDrag = savedBest.drag;
  yours = {
    id: "you",
    name: playerName || "You",
    drag: savedBest.drag,
    official: savedBest.official ?? null,
    repeats: null,
    points: savedBest.outline,
  };
  if (
    savedBest.pressureDrag !== undefined
    && savedBest.frictionDrag !== undefined
    && savedBest.liftSwing !== undefined
  ) {
    yoursScoreDetails = {
      pressureDrag: savedBest.pressureDrag,
      frictionDrag: savedBest.frictionDrag,
      liftSwing: savedBest.liftSwing,
    };
  }
}
// The visitor's shape the official desk is working on, while the call is out.
let askingFor: Entry | null = null;
let field: Field = "swirl";

// Whether the finished run of the shape on show has been booked: in the panel's history and on the board.
let booked = false;
let mainImportToken = 0;

function dismissHint(): void {
  stageHint.hidden = true;
}

function showStageHint(text: string): void {
  stageHint.textContent = text;
  stageHint.hidden = false;
}

let toolMode: ToolMode = "draw";
let camera: Camera = identityCamera();
let lastViewportW = 0;
let lastViewportH = 0;
let spaceDown = false;
let stagePan: { pointer: number; startX: number; startY: number; cam: Camera } | null = null;
const stageTouches = new Map<number, Point>();
let stagePinch: { dist: number; midX: number; midY: number; cam: Camera } | null = null;

function applyCamera(next: Camera): void {
  const vw = stageViewport.clientWidth;
  const vh = stageViewport.clientHeight;
  if (vw > 0 && vh > 0) {
    lastViewportW = vw;
    lastViewportH = vh;
  }
  camera = next;
  stagePlane.style.transform = `translate(${camera.tx.toFixed(2)}px, ${camera.ty.toFixed(2)}px) scale(${camera.zoom.toFixed(4)})`;
  zoomLabel.textContent = `${Math.round(camera.zoom * 100)} %`;
  zoomOutButton.disabled = camera.zoom <= 1.001;
  zoomFitButton.disabled = camera.zoom <= 1.001;
}

function setMoreOpen(open: boolean): void {
  stageBarExtra.hidden = !open;
  moreToolsDetails.open = open;
  moreToggleButton.setAttribute("aria-expanded", String(open));
  moreToggleButton.textContent = open ? "Less" : "More";
}
moreToggleButton.addEventListener("click", () => {
  setMoreOpen(Boolean(stageBarExtra.hidden));
});
moreToolsDetails.addEventListener("toggle", () => {
  stageBarExtra.hidden = !moreToolsDetails.open;
  moreToggleButton.setAttribute("aria-expanded", String(moreToolsDetails.open));
  moreToggleButton.textContent = moreToolsDetails.open ? "Less" : "More";
});

function setToolMode(next: ToolMode, announce = true): void {
  toolMode = next;
  stageBox.dataset.mode = next;
  for (const [id, button] of Object.entries(modeButtons) as [ToolMode, HTMLButtonElement][]) {
    button.setAttribute("aria-pressed", String(id === next));
  }
  panel.setHandlesMode(next === "move");
  if (!announce) return;
  if (next === "mirror") showStageHint("Mirror on: draw the top or bottom half from nose to tail");
  else if (next === "move") showStageHint("Drag any point directly, or tap Focus to zoom closer");
  else if (next === "pan") showStageHint(camera.zoom > 1.01 ? "Drag to pan around the zoomed tunnel" : "Tap Focus or + to zoom in before panning");
  else showStageHint("Draw around the cargo, or tap Mirror to draw one side");
}

function focusCargo(): void {
  const vw = stageViewport.clientWidth || 960;
  const vh = stageViewport.clientHeight || 480;
  applyCamera(focusOn(vw, vh, TUNNEL, 0.9, 0, 2.2));
}

function resetCamera(): void {
  applyCamera(identityCamera());
}

for (const [id, button] of Object.entries(modeButtons) as [ToolMode, HTMLButtonElement][]) {
  button.addEventListener("click", () => setToolMode(id));
}
zoomInButton.addEventListener("click", () => {
  const vw = stageViewport.clientWidth || 960;
  const vh = stageViewport.clientHeight || 480;
  applyCamera(zoomAt(camera, 1.35, vw / 2, vh / 2, vw, vh));
});
zoomOutButton.addEventListener("click", () => {
  const vw = stageViewport.clientWidth || 960;
  const vh = stageViewport.clientHeight || 480;
  applyCamera(zoomAt(camera, 1 / 1.35, vw / 2, vh / 2, vw, vh));
});
zoomFocusButton.addEventListener("click", focusCargo);
zoomFitButton.addEventListener("click", resetCamera);
barUndoButton.addEventListener("click", () => panel.undo());
barRedoButton.addEventListener("click", () => panel.redo());
barSmoothButton.addEventListener("click", () => {
  if (panel.smooth()) dismissHint();
});
engageFocusButton.addEventListener("click", () => {
  focusCargo();
  stageBox.scrollIntoView({ behavior: "smooth", block: "center" });
});
copyLlmPromptButton.addEventListener("click", () => {
  navigator.clipboard.writeText(buildLlmChallengePrompt(TUNNEL)).then(
    () => { llmPromptSay.textContent = "Copied prompt. Paste the model's JSON into Outline editor -> Paste."; },
    () => { llmPromptSay.textContent = "Copy failed."; },
  );
});

stageBox.dataset.mode = toolMode;
applyCamera(identityCamera());

window.addEventListener("resize", () => {
  const vw = stageViewport.clientWidth;
  const vh = stageViewport.clientHeight;
  if (vw > 0 && vh > 0 && lastViewportW > 0 && lastViewportH > 0) {
    applyCamera(rescaleCamera(camera, lastViewportW, lastViewportH, vw, vh));
  }
});

// Wheel zoom: Ctrl/Cmd+scroll always zooms; normal scroll zooms once already zoomed in so page scrolling never gets trapped.
stageViewport.addEventListener("wheel", event => {
  if (!(event.ctrlKey || event.metaKey || camera.zoom > 1.001)) return;
  event.preventDefault();
  const rect = stageViewport.getBoundingClientRect();
  const ax = event.clientX - rect.left;
  const ay = event.clientY - rect.top;
  const factor = event.deltaY < 0 ? 1.18 : 1 / 1.18;
  applyCamera(zoomAt(camera, factor, ax, ay, rect.width, rect.height));
}, { passive: false });

document.addEventListener("keydown", event => {
  if (event.code === "Space" && !(event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement || event.target instanceof HTMLButtonElement)) {
    spaceDown = true;
  }
});
document.addEventListener("keyup", event => {
  if (event.code === "Space") spaceDown = false;
});
window.addEventListener("blur", () => { spaceDown = false; });

function viewportPoint(event: PointerEvent): Point {
  const rect = stageViewport.getBoundingClientRect();
  return [event.clientX - rect.left, event.clientY - rect.top];
}

// Capture-phase touch pinch and pan handler so a second finger cancels any active stroke immediately.
stageViewport.addEventListener("pointerdown", event => {
  const [px, py] = viewportPoint(event);
  if (event.pointerType === "touch") {
    stageTouches.set(event.pointerId, [px, py]);
    if (stageTouches.size === 2) {
      pen.cancel();
      panel.cancel();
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
  stageBox.classList.add("panning");
  try {
    stageViewport.setPointerCapture(event.pointerId);
  } catch {
    // Ignore when capture is unsupported.
  }
}, true);

stageViewport.addEventListener("pointermove", event => {
  const [px, py] = viewportPoint(event);
  if (event.pointerType === "touch" && stageTouches.has(event.pointerId)) {
    stageTouches.set(event.pointerId, [px, py]);
    if (stagePinch && stageTouches.size === 2) {
      const pts = [...stageTouches.values()];
      const dist = Math.max(12, Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]));
      const midX = (pts[0][0] + pts[1][0]) / 2;
      const midY = (pts[0][1] + pts[1][1]) / 2;
      const vw = stageViewport.clientWidth || 1;
      const vh = stageViewport.clientHeight || 1;
      const zoomed = zoomAt(stagePinch.cam, dist / stagePinch.dist, stagePinch.midX, stagePinch.midY, vw, vh);
      applyCamera(panBy(zoomed, midX - stagePinch.midX, midY - stagePinch.midY, vw, vh));
      return;
    }
  }
  if (stagePan && stagePan.pointer === event.pointerId) {
    const vw = stageViewport.clientWidth || 1;
    const vh = stageViewport.clientHeight || 1;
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
    stageBox.classList.remove("panning");
  }
}
stageViewport.addEventListener("pointerup", endStagePointer);
stageViewport.addEventListener("pointercancel", endStagePointer);

designDetails.addEventListener("toggle", () => {
  if (designDetails.open) dismissHint();
});

// The zoomed-in outline editor dialog: quiet geometry editing while the tunnel pauses.
const bestPracticeAi = entries
  .filter(entry => entry !== bare && !NOT_AI.has(entry.id))
  .reduce((best, entry) => entry.drag < best.drag ? entry : best);

const drafter = attachDrafter(
  TUNNEL,
  guesser,
  school?.weights ?? null,
  {
    bare: bare.drag,
    bestAi: bestPracticeAi.drag,
    bestAiName: bestPracticeAi.name,
    search: challenge.search.practice,
  },
  {
    apply: (outline, stepLabel, designName) => {
      dismissHint();
      activeEntryId = null;
      const appliedName = designName && designName !== "Bare cargo" ? designName : "Your shape";
      loadFromElsewhere({ outline, name: appliedName, label: stepLabel, own: true, entry: "You" });
      showBoard();
      if (stageBox.getBoundingClientRect().top < 0) {
        stageBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    },
  },
);

openDrafterButton.addEventListener("click", () => {
  dismissHint();
  drafter.open(shape, panel.best(), label);
});

function load(outline: Outline | null, name: string): void {
  mainImportToken++;
  shape = outline;
  booked = false;
  label = name;
  tunnel.setShape(outline);
  // The bare cargo has no outline to export or copy.
  exportButton.disabled = outline === null;
  copyButton.disabled = outline === null;
  barSmoothButton.disabled = outline === null;
  copyButton.textContent = "Copy outline";
  fileSay.textContent = "";
  shapeLabel.textContent = name;
  // A page label may be translated; a name from the board is set as written just after (see showBoard).
  shapeLabel.translate = true;
  dragNumber.textContent = "–";
  statusLine.textContent = "measuring";
  dragSplit.hidden = true;
  hudShareSay.textContent = "";
  guessed = guesser ? guess(guesser, picture(outline)) : null;
  guessLine.textContent = guessed === null ? "" : "The school's guess before the run: " + guessed.toFixed(3);
  syncChallenge();
}

/**
 * The challenge's buttons act on the visitor's measured shape, so they work only while that shape is the
 * one on show: a visitor who loads another shape must not send or share the previous one by mistake.
 */
function syncChallenge(): void {
  const onShow = yours !== null && shape === yours.points;
  const hasShareable = yours !== null && yours.points !== null;
  officialButton.disabled = !onShow || askingFor === yours || yours?.official !== null;
  shareButton.disabled = !hasShareable;
  submitBoardButton.disabled = !hasShareable;
  hudVerdict.hidden = !hasShareable;
}

/**
 * Loads a shape that did not come from the panel and writes it into the panel's history as one step. A
 * shape with an entry name goes on the board under it once it is measured.
 */
function loadFromElsewhere(next: Shape): void {
  load(next.outline, next.name);
  awaitRow(next);
  panel.record(next);
}

/**
 * Whether the shape just loaded gets the visitor's row once it is measured. A shape with an entry name does,
 * except the one that has the row already: it keeps it, with its official score and any call still out.
 */
function awaitRow(next: Shape): void {
  awaitingResult = next.entry !== null && yours?.points !== next.outline;
  awaitingOwn = next.own;
  yoursName = next.entry ?? "You";
}

function syncPlayerProgress(): void {
  const { unlocked, total, next } = unlockSummary(entries, bare, bestOwnDrag);
  if (attemptCount === 0 && bestOwnDrag === null) {
    attemptLine.textContent = "";
  } else {
    const parts: string[] = [];
    if (attemptCount > 0) parts.push(`Attempt #${attemptCount}`);
    if (bestOwnDrag !== null) parts.push(`Personal best ${bestOwnDrag.toFixed(3)}`);
    if (lastDeltaMessage) parts.push(lastDeltaMessage);
    attemptLine.textContent = parts.join(" · ");
  }
  if (next) {
    const span = Math.max(0.05, bare.drag - next.drag);
    const doneRatio = bestOwnDrag === null ? 0 : Math.max(0, Math.min(1, (bare.drag - bestOwnDrag) / span));
    nextTargetFill.style.width = `${Math.round(doneRatio * 100)}%`;
    nextTargetBar.hidden = false;
    nextTargetLine.textContent = bestOwnDrag === null
      ? `Measure one fairing to unlock models (first: ${next.name}, ${next.drag.toFixed(3)})`
      : `Next to beat: ${next.name} (${next.drag.toFixed(3)}) · ${(bestOwnDrag - next.drag).toFixed(3)} to go`;
  } else {
    nextTargetFill.style.width = "100%";
    nextTargetBar.hidden = false;
    nextTargetLine.textContent = `${unlocked} of ${total} designer shapes beaten`;
  }
}

function syncUnlockStatus(newlyUnlocked: readonly Entry[] = []): void {
  syncPlayerProgress();
  const { unlocked, total, next } = unlockSummary(entries, bare, bestOwnDrag);
  if (newlyUnlocked.length > 0) {
    const hardest = newlyUnlocked.reduce((best, item) => item.drag < best.drag ? item : best);
    const tail = next
      ? ` Next to unlock: ${next.name} (${next.drag.toFixed(3)}).`
      : " All designer shapes are now unlocked.";
    unlockStatusLine.textContent = `Unlocked ${newlyUnlocked.length} ${newlyUnlocked.length === 1 ? "shape" : "shapes"} (down to ${hardest.name}). ${unlocked} of ${total} unlocked.${tail}`;
    return;
  }
  if (unlocked === 0) {
    unlockStatusLine.textContent = `0 of ${total} designer shapes unlocked. Measure a shape of your own to start unlocking the leaderboard.`;
  } else if (next) {
    unlockStatusLine.textContent = `${unlocked} of ${total} designer shapes unlocked (your best: ${bestOwnDrag!.toFixed(3)}). Beat ${next.drag.toFixed(3)} to unlock ${next.name}.`;
  } else {
    unlockStatusLine.textContent = `All ${total} designer shapes unlocked (your best: ${bestOwnDrag!.toFixed(3)}).`;
  }
}

function showBoard(): void {
  renderBoard(boardBody, entries, yours, bare, entry => {
    if (!isUnlocked(entry, bare, yours, bestOwnDrag)) return;
    dismissHint();
    activeEntryId = entry.id;
    const mine = entry === yours;
    loadFromElsewhere({
      outline: entry.points, name: mine && entry.name === "You" ? "Your shape" : entry.name,
      label: "showed " + (mine ? "your shape" : entry.name), own: mine && entry.name === "You",
      entry: mine ? entry.name : null,
    });
    // The name of a designer or of a player stays as written in every language.
    shapeLabel.translate = mine ? entry.name === "You" : entry === bare;
    showBoard();
    if (stageBox.getBoundingClientRect().top < 0) {
      stageBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, {
    activeId: activeEntryId,
    bestOwnDrag,
    filter: boardFilter,
    filterHost: boardFilters,
    onFilterChange: nextFilter => {
      boardFilter = nextFilter;
      showBoard();
    },
    expanded: boardExpanded,
    foot: boardFoot,
    onToggleExpand: () => {
      boardExpanded = !boardExpanded;
      showBoard();
    },
  });
}

/** Before the measurement window opens: the mean drag of the last 1200 steps, once twice as many have run. */
function roughDrag(): number | null {
  const per = tunnel.stepsPerSample;
  const have = Math.floor(tunnel.time() / per), span = Math.ceil(1200 / per);
  if (have <= 2 * span) return null;
  let sum = 0;
  for (let i = have - span; i < have; i++) sum += tunnel.dragSamples[i];
  return sum / span;
}

/** Books the drag of a finished run: the panel's step gets it, and a shape waiting for its row gets one. */
function book(score: Score): void {
  if (!Number.isFinite(score.drag)) return;
  const drag = score.drag;
  booked = true;
  panel.measured(shape, drag);
  let newlyUnlocked: Entry[] = [];
  if (awaitingOwn && shape !== null) {
    attemptCount++;
    saveNumberKey(ATTEMPTS_KEY, attemptCount);
    const prevBest = bestOwnDrag;
    const prevRun = lastOwnDrag;
    lastOwnDrag = drag;
    saveNumberKey(LAST_OWN_DRAG_KEY, drag);
    if (prevBest === null || drag < prevBest) {
      lastDeltaMessage = prevBest === null ? "First score recorded." : "New personal best.";
      newlyUnlocked = entries.filter(entry =>
        entry !== bare && (prevBest === null || prevBest > entry.drag) && drag <= entry.drag,
      );
      bestOwnDrag = drag;
      saveBestOwnDrag(drag);
      saveBestRecord({
        outline: shape.map(([x, y]): Point => [x, y]),
        drag,
        pressureDrag: score.pressureDrag,
        frictionDrag: score.frictionDrag,
        liftSwing: score.liftSwing,
        official: null,
      });
    } else if (prevRun !== null && Math.abs(drag - prevRun) >= 0.0005) {
      const diff = Math.abs(drag - prevRun).toFixed(3);
      lastDeltaMessage = drag < prevRun ? `${diff} better than last run.` : `${diff} slower than last run.`;
    } else {
      lastDeltaMessage = "";
    }
  }
  const wasOwn = awaitingOwn;
  awaitingOwn = false;
  if (awaitingResult) {
    awaitingResult = false;
    const displayName = wasOwn && playerName ? playerName : yoursName;
    yours = { id: "you", name: displayName, drag, official: null, repeats: null, points: shape };
    yoursScoreDetails = {
      pressureDrag: score.pressureDrag,
      frictionDrag: score.frictionDrag,
      liftSwing: score.liftSwing,
    };
    activeEntryId = yours.id;
    showBoard();
    syncUnlockStatus(newlyUnlocked);
    showChallenge(yours);
  } else if (newlyUnlocked.length > 0) {
    showBoard();
    syncUnlockStatus(newlyUnlocked);
  }
}

function report(): void {
  const score = tunnel.score();
  progressBar.style.width = (100 * Math.min(1, tunnel.time() / tunnel.steps)).toFixed(1) + "%";
  // A run that ends while a point moves is booked at once: letting go loads the moved shape, and the
  // finished run of the shape before it would be lost.
  if (score?.done && !booked && tunnel.health() !== "unstable") book(score);
  // While a point moves the tunnel still runs the shape before the move: its number is not this shape's.
  if (panel.previewing()) {
    dragNumber.textContent = "–";
    dragSplit.hidden = true;
    statusLine.textContent = "let go of the point to measure this shape";
    return;
  }
  if (tunnel.health() === "unstable" || (score && !Number.isFinite(score.drag))) {
    dragSplit.hidden = true;
    statusLine.textContent = "The flow became unstable for this shape. That happens to tall ones; try a lower one.";
    return;
  }
  if (!score) {
    dragSplit.hidden = true;
    const rough = roughDrag();
    if (rough !== null) dragNumber.textContent = "~" + rough.toFixed(2);
    statusLine.textContent = "letting the flow settle, the number is rough";
    return;
  }
  dragNumber.textContent = score.drag.toFixed(3);
  const pShare = score.drag > 0 ? Math.max(0, Math.min(100, (score.pressureDrag / score.drag) * 100)) : 50;
  const fShare = 100 - pShare;
  splitPressureBar.style.width = pShare.toFixed(1) + "%";
  splitFrictionBar.style.width = fShare.toFixed(1) + "%";
  const wake = score.liftSwing > 0.01 ? " · Shedding ±" + score.liftSwing.toFixed(2) : " · Steady wake";
  splitText.textContent = "Pressure " + score.pressureDrag.toFixed(2) + " (" + Math.round(pShare) + " %) · Friction "
    + score.frictionDrag.toFixed(2) + " (" + Math.round(fShare) + " %)" + wake;
  dragSplit.hidden = false;
  const change = 100 * (score.drag / bare.drag - 1);
  const versusCargo = Math.abs(change) < 0.05
    ? "same as the bare cargo"
    : Math.abs(change).toFixed(1) + " % " + (change < 0 ? "less" : "more") + " drag than the bare cargo";
  if (!score.done) {
    statusLine.textContent = "measuring, " + versusCargo + " so far";
    return;
  }
  statusLine.textContent = versusCargo + ".";
  if (guessed !== null) {
    const off = 100 * (guessed / score.drag - 1);
    guessLine.textContent = "The school's guess before the run was " + guessed.toFixed(3) + ", "
      + Math.abs(off).toFixed(1) + " % " + (off < 0 ? "low" : "high") + ".";
  }
}

/** Builds the current visitor share payload, or null before any shape has been measured. */
function currentShareData(): ShareResultData | null {
  if (!yours?.points) return null;
  return buildShareData({
    playerName: playerName || yours.name,
    outline: yours.points,
    practiceDrag: yours.drag,
    bare,
    entries,
    notAiIds: NOT_AI,
    pressureDrag: yoursScoreDetails?.pressureDrag ?? null,
    frictionDrag: yoursScoreDetails?.frictionDrag ?? null,
    liftSwing: yoursScoreDetails?.liftSwing ?? null,
    officialDrag: yours.official?.drag ?? null,
    officialSpread: yours.official?.spread ?? null,
  });
}

function syncHudVerdictLinks(): void {
  const data = currentShareData();
  if (!data) return;
  const pageBase = location.protocol.startsWith("http") ? location.href.split("#")[0] : SITE_URL;
  const postText = buildSharePost(data, pageBase);
  const urls = buildShareUrls(data, postText, pageBase);
  hudPostXLink.href = urls.x;
}

function setPlayerName(raw: string, source: "hud" | "share"): void {
  playerName = raw.trim().slice(0, 32);
  savePlayerName(playerName);
  if (source !== "hud" && hudPlayerNameInput.value !== raw) hudPlayerNameInput.value = raw;
  if (source !== "share" && shareNameInput.value !== raw) shareNameInput.value = raw;
  if (yours) {
    yours.name = playerName || "You";
    showBoard();
  }
  syncHudVerdictLinks();
  if (shareDialog.open) syncShareDialog(false);
}

hudPlayerNameInput.value = playerName;
hudPlayerNameInput.addEventListener("input", () => setPlayerName(hudPlayerNameInput.value, "hud"));
hudCopyLinkButton.addEventListener("click", () => {
  if (!yours?.points) return;
  const pageBase = location.protocol.startsWith("http") ? location.href.split("#")[0] : SITE_URL;
  navigator.clipboard.writeText(shapeLink(pageBase, yours.points)).then(
    () => { hudShareSay.textContent = "Copied direct playable shape link."; },
    () => { hudShareSay.textContent = "Copy failed."; },
  );
});
hudSubmitBoardButton.addEventListener("click", () => {
  const data = currentShareData();
  if (!data) return;
  const pageBase = location.protocol.startsWith("http") ? location.href.split("#")[0] : SITE_URL;
  window.open(buildLeaderboardIssueUrl(data, pageBase), "_blank", "noopener");
});

/** The practice place of the visitor's shape. The official place waits for the desk. */
function showChallenge(entry: Entry): void {
  const data = currentShareData();
  if (data) {
    const names = highlightBeatenNames(data.beatenLlms, 3);
    const sample = names.length > 0 ? ` (including ${names.join(", ")})` : "";
    const summary = data.beatenLlms.length === 0
      ? `Rank #${data.place} of ${data.of}. Keep sculpting to beat your first AI model.`
      : `Rank #${data.place} of ${data.of} · Beat ${data.beatenLlms.length} of ${data.totalLlms} AI models${sample}.`;
    beatenSummaryLine.textContent = summary;
    hudRankLine.textContent = summary;
    syncHudVerdictLinks();
  } else {
    beatenSummaryLine.textContent = "";
    hudRankLine.textContent = "";
  }
  practiceLine.textContent = "Practice judge, the tunnel of this page: " + entry.drag.toFixed(3)
    + ". Among the designers' typical shapes in the same tunnel, " + placeText(entry.drag, practiceLadder)
    + ". The long search's winner reads " + challenge.search.practice.toFixed(3) + " here.";
  officialLine.textContent = "";
  officialButton.textContent = "Get the official score";
  shareButton.textContent = "Share score & card";
  syncChallenge();
}

officialButton.addEventListener("click", async () => {
  const asked = yours;
  if (!asked) return;
  askingFor = asked;
  syncChallenge();
  officialButton.textContent = "Asking the desk";
  officialLine.textContent = "Asking the official desk on Hugging Face. A desk that has slept takes about a minute "
    + "to wake.";
  const answer = await askDesk(asked.points);
  // A call for a newer shape may have started meanwhile; its marker is its own to clear.
  if (askingFor === asked) askingFor = null;
  // A new shape may have been measured meanwhile, and then its own lines have replaced these.
  if (yours !== asked) {
    syncChallenge();
    return;
  }
  officialButton.textContent = "Ask again";
  syncChallenge();
  // Another shape on show: an answer placed now would read as the score of that shape.
  if (shape !== asked.points) {
    officialLine.textContent = "The desk's answer came while another shape was on show, so it was set aside. "
      + "Show your shape again with its row on the board to ask once more.";
    return;
  }
  if (!answer.ok) {
    // Hugging Face lends card time per address and asks for a token past a small allowance. A visitor
    // signed in on the desk's own page gets more, so the way there is the one to offer.
    const reason = /ZeroGPU/.test(answer.error)
      ? "Hugging Face has no free card time left today for calls from this page at your address"
      : answer.error;
    const desk = document.createElement("a");
    desk.href = DESK_PAGE;
    desk.textContent = "the official desk";
    officialLine.replaceChildren("No official score: " + reason + ". Copy the outline and paste it at ", desk,
      " yourself; signed in to Hugging Face you get more card time there.");
    return;
  }
  if (answer.judge !== challenge.judge) {
    officialLine.textContent = "The desk answered with judge " + answer.judge + " and the board was scored by "
      + "judge " + challenge.judge + ", so the two are not compared.";
    return;
  }
  officialButton.textContent = "Official score in";
  asked.official = { drag: answer.drag, spread: answer.spread };
  if (asked.points && bestOwnDrag !== null && Math.abs(asked.drag - bestOwnDrag) < 1e-6) {
    saveBestRecord({
      outline: asked.points.map(([x, y]): Point => [x, y]),
      drag: asked.drag,
      pressureDrag: yoursScoreDetails?.pressureDrag,
      frictionDrag: yoursScoreDetails?.frictionDrag,
      liftSwing: yoursScoreDetails?.liftSwing,
      official: asked.official,
    });
  }
  syncChallenge();
  showBoard();
  const verdict = answer.drag < challenge.search.official
    ? " That is below every AI designer's median and below the long search."
    : answer.drag < bestAi.median ? " That is below every AI designer's median." : "";
  officialLine.textContent = "Official judge, the desk on Hugging Face: " + answer.drag.toFixed(3) + " ±"
    + (answer.spread / 2).toFixed(3) + ". Among the designers' median official drags on the exam board, "
    + placeText(answer.drag, officialLadder) + "." + verdict
    + " One shape of yours against the middle attempt of each designer.";
});

// ---- Universal Share Modal (1200x630 PNG card + every social network / OS share sheet + leaderboard submit).
function renderCurrentShareCard(): ShareResultData | null {
  const data = currentShareData();
  if (!data) return null;
  const onShow = yours !== null && shape === yours.points && tunnel.health() === "ok";
  let snapshot: HTMLCanvasElement | null = null;
  if (onShow) {
    paintFlow(field);
    snapshot = flowCanvas.hidden ? viewCanvas : flowCanvas;
  }
  renderShareCard(shareCardCanvas, data, TUNNEL, snapshot);
  if (onShow && flowCanvas.hidden) {
    paintOverlay(ctx, projection, TUNNEL, pen.stroke());
    panel.paint(ctx);
    paintProbe();
  }
  return data;
}

function triggerCardDownload(data: ShareResultData, blob: Blob): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `tunnel-taught-rank-${data.place}-drag-${data.practiceDrag.toFixed(3)}.png`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function syncShareDialog(resetText: boolean): ShareResultData | null {
  const data = renderCurrentShareCard();
  if (!data) return null;
  const pageBase = location.protocol.startsWith("http") ? location.href.split("#")[0] : SITE_URL;
  if (resetText) {
    shareTextArea.value = buildSharePost(data, pageBase);
  }
  const urls = buildShareUrls(data, shareTextArea.value, pageBase);
  shareLinks.x.href = urls.x;
  shareLinks.bluesky.href = urls.bluesky;
  shareLinks.linkedin.href = urls.linkedin;
  shareLinks.threads.href = urls.threads;
  shareLinks.reddit.href = urls.reddit;
  shareLinks.hackernews.href = urls.hackernews;
  shareLinks.whatsapp.href = urls.whatsapp;
  shareLinks.telegram.href = urls.telegram;
  shareLinks.email.href = urls.email;
  shareLinks.leaderboardIssue.href = urls.leaderboardIssue;
  return data;
}

function openShareModal(): void {
  shareNameInput.value = playerName;
  shareSay.textContent = "";
  shareNativeButton.hidden = typeof navigator.share !== "function";
  shareDownloadButton.classList.toggle("primary", shareNativeButton.hidden);
  if (!syncShareDialog(true)) return;
  shareDialog.showModal();
  (shareNativeButton.hidden ? shareDownloadButton : shareNativeButton).focus({ preventScroll: true });
}

shareButton.addEventListener("click", openShareModal);
hudShareButton.addEventListener("click", openShareModal);
hudDownloadCardButton.addEventListener("click", async () => {
  const data = renderCurrentShareCard();
  if (!data) return;
  const blob = await canvasToPngBlob(shareCardCanvas);
  if (!blob) {
    hudShareSay.textContent = "Could not render PNG image.";
    return;
  }
  triggerCardDownload(data, blob);
  hudShareSay.textContent = "Downloaded 1200×630 PNG score card.";
});
hudCopyCardButton.addEventListener("click", async () => {
  const data = renderCurrentShareCard();
  if (!data) return;
  const blob = await canvasToPngBlob(shareCardCanvas);
  if (!blob) {
    hudShareSay.textContent = "Could not render PNG image.";
    return;
  }
  if (typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
    try {
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      hudShareSay.textContent = "Copied score card image to clipboard. Paste it into any app.";
      return;
    } catch {
      // Fall back to direct PNG download below when clipboard image permission is unavailable.
    }
  }
  triggerCardDownload(data, blob);
  hudShareSay.textContent = "Downloaded 1200×630 PNG score card.";
});
submitBoardButton.addEventListener("click", () => {
  const data = currentShareData();
  if (!data) return;
  const pageBase = location.protocol.startsWith("http") ? location.href.split("#")[0] : SITE_URL;
  window.open(buildLeaderboardIssueUrl(data, pageBase), "_blank", "noopener");
});
shareCloseButton.addEventListener("click", () => shareDialog.close());
shareDialog.addEventListener("click", event => {
  if (event.target === shareDialog) shareDialog.close();
});
shareNameInput.addEventListener("input", () => setPlayerName(shareNameInput.value, "share"));
shareTextArea.addEventListener("input", () => syncShareDialog(false));

shareDownloadButton.addEventListener("click", async () => {
  const data = currentShareData();
  if (!data) return;
  const blob = await canvasToPngBlob(shareCardCanvas);
  if (!blob) {
    shareSay.textContent = "Could not render PNG image.";
    return;
  }
  triggerCardDownload(data, blob);
  shareSay.textContent = "Downloaded 1200×630 PNG score card.";
});

shareCopyImageButton.addEventListener("click", async () => {
  const blob = await canvasToPngBlob(shareCardCanvas);
  if (!blob || typeof ClipboardItem === "undefined" || !navigator.clipboard?.write) {
    shareSay.textContent = "Image clipboard copy is not supported in this browser. Use Download PNG instead.";
    return;
  }
  try {
    await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
    shareSay.textContent = "Copied score card image to clipboard. Paste it into any app.";
  } catch {
    shareSay.textContent = "Could not copy image to clipboard. Use Download PNG instead.";
  }
});

shareCopyTextButton.addEventListener("click", () => {
  navigator.clipboard.writeText(shareTextArea.value).then(
    () => { shareSay.textContent = "Copied post text to clipboard."; },
    () => { shareSay.textContent = "Copy failed."; },
  );
});

shareCopyLinkButton.addEventListener("click", () => {
  if (!yours?.points) return;
  const pageBase = location.protocol.startsWith("http") ? location.href.split("#")[0] : SITE_URL;
  navigator.clipboard.writeText(shapeLink(pageBase, yours.points)).then(
    () => { shareSay.textContent = "Copied direct playable shape link."; },
    () => { shareSay.textContent = "Copy failed."; },
  );
});

shareNativeButton.addEventListener("click", async () => {
  const data = currentShareData();
  if (!data || typeof navigator.share !== "function") return;
  const pageBase = location.protocol.startsWith("http") ? location.href.split("#")[0] : SITE_URL;
  const blob = await canvasToPngBlob(shareCardCanvas);
  const payload: ShareData = {
    title: `Tunnel-Taught: Rank #${data.place} (drag ${data.practiceDrag.toFixed(3)})`,
    text: shareTextArea.value,
    url: pageBase,
  };
  if (blob) {
    const file = new File([blob], `tunnel-taught-score-${data.practiceDrag.toFixed(3)}.png`, { type: "image/png" });
    if (typeof navigator.canShare === "function" && navigator.canShare({ files: [file] })) {
      payload.files = [file];
    }
  }
  try {
    await navigator.share(payload);
    shareSay.textContent = "Shared.";
  } catch {
    // User dismissed the OS share sheet.
  }
});

const pen = attachPen(viewCanvas, projection, TUNNEL, (outline, mirrored) => {
  dismissHint();
  activeEntryId = null;
  loadFromElsewhere({
    outline,
    name: "Your shape",
    label: mirrored ? "drew a mirrored outline" : "drew a new outline",
    own: true,
    entry: "You",
  });
  showBoard();
}, event => toolMode === "pan" || stageTouches.size >= 2 || spaceDown || panel.grab(event), {
  getMode: () => toolMode,
  getZoom: () => camera.zoom,
  onShortStroke: mode => {
    showStageHint(mode === "mirror"
      ? "Trace a longer curve from nose to tail along one side"
      : "Draw a fuller curve around the cargo (or tap Mirror to draw one side)");
  },
  onDrawingChange: drawing => {
    if (drawing && toolMode === "mirror") showStageHint("Mirror preview: release when the green outline wraps the cargo");
  },
});

startWallButton.addEventListener("click", () => {
  dismissHint();
  activeEntryId = null;
  loadFromElsewhere({ outline: funPreset("wall", TUNNEL), name: "Blunt wall", label: "loaded blunt wall", own: true, entry: "You" });
  showBoard();
});
startReverseButton.addEventListener("click", () => {
  dismissHint();
  activeEntryId = null;
  loadFromElsewhere({ outline: funPreset("reverse", TUNNEL), name: "Reverse drop", label: "loaded reverse drop", own: true, entry: "You" });
  showBoard();
});
startRandomButton.addEventListener("click", () => {
  dismissHint();
  activeEntryId = null;
  loadFromElsewhere({ outline: funPreset("random", TUNNEL), name: "Random fairing", label: "rolled random fairing", own: true, entry: "You" });
  showBoard();
});

byId("clear", HTMLButtonElement).addEventListener("click", () => {
  activeEntryId = bare.id;
  loadFromElsewhere({ outline: null, name: "Bare cargo", label: "bare cargo", own: false, entry: null });
  showBoard();
});
byId("again", HTMLButtonElement).addEventListener("click", () => load(shape, label));
// The official desk reads the outline as JSON: [[x, y], ...] in cargo diameters, as the tunnel has it.
copyButton.addEventListener("click", () => {
  const copied = shape;
  if (!copied) return;
  // The answer can come after another shape was loaded; it is only shown for the shape it belongs to.
  const say = (text: string) => { if (shape === copied) copyButton.textContent = text; };
  navigator.clipboard.writeText(JSON.stringify(copied)).then(() => say("Copied"), () => say("Copy failed"));
});

function applyImportedDesign(result: ParseDesignResult): void {
  if (!result.ok) {
    fileSay.textContent = result.error;
    return;
  }
  const importedName = result.design.name ?? "Your shape";
  dismissHint();
  activeEntryId = null;
  loadFromElsewhere({
    outline: result.design.points,
    name: importedName,
    label: "imported " + importedName,
    own: true,
    entry: "You",
  });
  showBoard();
  fileSay.textContent = `Imported ${importedName} (${result.design.points.length} points).`;
}

async function importMainFile(file: File): Promise<void> {
  const token = ++mainImportToken;
  const result = await readDesignFile(file, TUNNEL);
  if (token !== mainImportToken) return;
  applyImportedDesign(result);
}

importButton.addEventListener("click", () => importFileInput.click());
importFileInput.addEventListener("change", () => {
  const file = importFileInput.files?.[0];
  importFileInput.value = "";
  if (!file) return;
  void importMainFile(file);
});

exportButton.addEventListener("click", () => {
  if (!shape) return;
  const score = tunnel.score();
  const filename = exportFileName(label, "json");
  const content = serializeDesignJson(shape, {
    name: label,
    practiceDrag: score?.done ? score.drag : null,
    schoolGuess: guessed,
  });
  downloadTextFile(filename, content, "application/json;charset=utf-8");
  fileSay.textContent = `Exported ${filename}.`;
});

stageBox.addEventListener("dragover", event => {
  if (!event.dataTransfer?.types.includes("Files")) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = "copy";
  stageBox.classList.add("drop-active");
});
stageBox.addEventListener("dragleave", event => {
  if (!stageBox.contains(event.relatedTarget as Node | null)) {
    stageBox.classList.remove("drop-active");
  }
});
stageBox.addEventListener("drop", event => {
  event.preventDefault();
  stageBox.classList.remove("drop-active");
  const file = event.dataTransfer?.files?.[0];
  if (!file) return;
  void importMainFile(file);
});
// ---- The field picker and the probe.

const FIELD_KEYS: Record<Field, string> = {
  swirl: "Swirl: warm turns counter-clockwise, cold clockwise.",
  speed: "Speed: the darker, the faster.",
  pressure: "Pressure, averaged over a vortex's passing: warm above the air beside the tunnel's edge, cold below.",
};
const PROBE_HELP = "Point at the tunnel, or tap it, to read the flow there.";
// A read at most this often while the probe rests on a point: the flow under it keeps moving.
const PROBE_MS = 150;
// Where the probe reads, in the tunnel; null while no pointer is over it and nothing was tapped.
let probeAt: Point | null = null;
// Whether the probe's mark is drawn: a finger covers the point it reads, a mouse pointer does not.
let probeMarked = false;
let probeOut = false, probeAsked = -Infinity;

function showField(): void {
  // A radio may have been ticked before the page was ready to listen.
  field = (Object.keys(fieldInputs) as Field[]).find(name => fieldInputs[name].checked) ?? field;
  fieldKey.textContent = FIELD_KEYS[field];
  probeAsked = -Infinity;
}
for (const input of Object.values(fieldInputs)) {
  input.addEventListener("change", () => {
    if (input.checked) showField();
  });
}
showField();

function aim(event: PointerEvent): void {
  if (stagePan || stagePinch) return;
  const box = viewCanvas.getBoundingClientRect();
  probeAt = projection.toTunnel(
    (event.clientX - box.left) * viewCanvas.width / box.width,
    (event.clientY - box.top) * viewCanvas.height / box.height,
  );
  probeMarked = event.pointerType !== "mouse";
}
viewCanvas.addEventListener("pointermove", aim);
viewCanvas.addEventListener("pointerdown", aim);
viewCanvas.addEventListener("pointerleave", event => {
  // A finger lifts off and leaves; the value it tapped stays until the next tap.
  if (event.pointerType !== "mouse") return;
  probeAt = null;
  probeLine.textContent = PROBE_HELP;
});

/** Two decimals, and 0.00 for a value that rounds to it from below: "-0.00" reads as a sign that is not there. */
function two(value: number): string {
  return (Math.abs(value) < 0.005 ? 0 : value).toFixed(2);
}

/** "x 1.50, y 0.60: speed 1.23 times the wind" */
function probeText(at: Point, flow: FlowSample): string {
  const where = "x " + two(at[0]) + ", y " + two(at[1]) + ": ";
  if (flow.solid) return where + "inside the body.";
  if (field === "speed") return where + "speed " + two(flow.speed) + " times the wind.";
  if (field === "pressure") {
    return where + "pressure coefficient " + two(flow.pressure)
      + (flow.pressure >= 0 ? ", above" : ", below") + " the air at the tunnel's edge.";
  }
  const way = Math.abs(flow.swirl) < 0.05 ? "" : flow.swirl > 0 ? ", counter-clockwise" : ", clockwise";
  return where + "swirl " + two(flow.swirl) + " wind speeds per diameter" + way + ".";
}

/** Asks the tunnel for the flow under the probe, one read at a time. */
function readProbe(now: number): void {
  const at = probeAt;
  if (!at || probeOut || now - probeAsked < PROBE_MS) return;
  probeOut = true;
  probeAsked = now;
  const { i, j } = cellAt(TUNNEL, at);
  sample(i, j).then(flow => {
    // The pointer may have left meanwhile; then the help stays.
    if (probeAt) probeLine.textContent = probeText(at, flow);
  }, () => {
    // A lost device refuses the read, and the status line says so.
  }).finally(() => {
    probeOut = false;
  });
}

function paintProbe(): void {
  if (!probeAt || !probeMarked) return;
  const [x, y] = projection.toCanvas(probeAt);
  const scale = viewCanvas.width / viewCanvas.getBoundingClientRect().width;
  ctx.beginPath();
  ctx.arc(x, y, 6 * scale, 0, 2 * Math.PI);
  ctx.moveTo(x - 10 * scale, y);
  ctx.lineTo(x + 10 * scale, y);
  ctx.moveTo(x, y - 10 * scale);
  ctx.lineTo(x, y + 10 * scale);
  ctx.lineWidth = 1.5 * scale;
  ctx.strokeStyle = "rgba(23,24,26,0.8)";
  ctx.stroke();
}

function frame(now: number): void {
  if (drafter.isOpen()) {
    requestAnimationFrame(frame);
    return;
  }
  const health = tunnel.health();
  if (health === "lost") {
    statusLine.textContent = "The graphics device was reset. Reload the page.";
    return;
  }
  if (health === "ok") tunnel.advanceFrame();
  paintFlow(field);
  const rect = viewCanvas.getBoundingClientRect();
  const uiScale = rect.width > 0 ? viewCanvas.width / rect.width : 1;
  paintOverlay(ctx, projection, TUNNEL, pen.stroke(), {
    uiScale,
    preview: pen.preview(),
    mirrorAxis: toolMode === "mirror",
    best: panel.handlesVisible() ? null : panel.best(),
  });
  panel.paint(ctx);
  paintProbe();
  readProbe(now);
  report();
  requestAnimationFrame(frame);
}

byId("note", HTMLElement).textContent = exam.note + computedOn;
showBoard();
syncUnlockStatus();
if (yours) showChallenge(yours);
// A link from "Copy text and link" carries a shape, not a score: the tunnel measures it again here.
const sharedShape = readShapeLink(location.hash, TUNNEL);
if (sharedShape) {
  dismissHint();
  activeEntryId = null;
  loadFromElsewhere({
    outline: sharedShape, name: "Shared shape", label: "opened a shared shape", own: false, entry: "Shared shape",
  });
  showBoard();
} else {
  loadFromElsewhere({ outline: null, name: "Bare cargo", label: "bare cargo", own: false, entry: null });
}
requestAnimationFrame(frame);
