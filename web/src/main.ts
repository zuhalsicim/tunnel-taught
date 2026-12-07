import { renderBoard, type Entry } from "./board.ts";
import exam from "./data/exam.json";
import { attachPen } from "./draw.ts";
import { TUNNEL } from "./tunnel/config.ts";
import { makeCpuTunnel } from "./tunnel/cpu.ts";
import { makeGpuTunnel } from "./tunnel/gpu.ts";
import { guess, picture, readGuesser, type Guesser } from "./school.ts";
import type { Outline, Tunnel } from "./tunnel/types.ts";
import { context2d, makeCpuFlowPainter, makeProjection, paintOverlay } from "./view.ts";

interface Backend {
  tunnel: Tunnel;
  /** Paints the flow that lies under the overlay. */
  paintFlow(showSpeed: boolean): void;
  /** The closing sentence of the note: where the flow is computed. */
  computedOn: string;
}

function byId<T extends HTMLElement>(id: string, kind: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof kind)) throw new Error(`index.html has no #${id} of the expected kind.`);
  return element;
}

const viewCanvas = byId("view", HTMLCanvasElement);
const flowCanvas = byId("flow", HTMLCanvasElement);
const progressBar = byId("prog", HTMLElement);
const shapeLabel = byId("who", HTMLElement);
const dragNumber = byId("drag", HTMLElement);
const statusLine = byId("status", HTMLElement);
const modeButton = byId("mode", HTMLButtonElement);
const copyButton = byId("copy", HTMLButtonElement);
const boardBody = byId("board", HTMLElement);
const guessLine = byId("guess", HTMLElement);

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
      paintFlow: showSpeed => {
        gpu.render(showSpeed);
        ctx.clearRect(0, 0, viewCanvas.width, viewCanvas.height);
      },
      computedOn: " The flow is computed on your graphics card (WebGPU).",
    };
  }
  const cpu = makeCpuTunnel(TUNNEL);
  return {
    tunnel: cpu,
    paintFlow: makeCpuFlowPainter(cpu, ctx, TUNNEL),
    computedOn: " Your browser has no WebGPU, so the flow is computed on the processor and takes about a minute per shape.",
  };
}

const { tunnel, paintFlow, computedOn } = await openBackend();

// The school's drag guesser (school/train_guesser.py). The page works without it if the file does not come,
// and does not wait for it longer than a few seconds: the tunnel must not hang on a stalled download.
// An AbortController and a timer, which every browser with top-level await has; AbortSignal.timeout is newer.
const GUESSER_WAIT_MS = 5000;
async function loadGuesser(): Promise<Guesser | null> {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), GUESSER_WAIT_MS);
  try {
    const response = await fetch("./school/guesser.bin", { signal: stop.signal });
    if (!response.ok) return null;
    return readGuesser(new Float32Array(await response.arrayBuffer()));
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}
const guesser = await loadGuesser();
let guessed: number | null = null;

let shape: Outline | null = null;
let label = "Bare cargo";
let yours: Entry | null = null;
// True while a shape the visitor has just drawn is being measured: its final drag goes on the board.
let awaitingResult = false;
let showSpeed = false;

function load(outline: Outline | null, name: string): void {
  shape = outline;
  label = name;
  tunnel.setShape(outline);
  // The bare cargo has no outline to copy.
  copyButton.disabled = outline === null;
  copyButton.textContent = "Copy outline";
  shapeLabel.textContent = name;
  dragNumber.textContent = "–";
  statusLine.textContent = "measuring";
  guessed = guesser ? guess(guesser, picture(outline)) : null;
  guessLine.textContent = guessed === null ? "" : "The school's guess before the run: " + guessed.toFixed(3);
}

function showBoard(): void {
  renderBoard(boardBody, entries, yours, bare, entry => {
    awaitingResult = false;
    load(entry.points, entry === yours ? "Your shape" : entry.name);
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

function report(): void {
  const score = tunnel.score();
  progressBar.style.width = (100 * Math.min(1, tunnel.time() / tunnel.steps)).toFixed(1) + "%";
  if (tunnel.health() === "unstable") {
    statusLine.textContent = "The flow became unstable for this shape. That happens to tall ones; try a lower one.";
    return;
  }
  if (!score) {
    const rough = roughDrag();
    if (rough !== null) dragNumber.textContent = "~" + rough.toFixed(2);
    statusLine.textContent = "letting the flow settle, the number is rough";
    return;
  }
  dragNumber.textContent = score.drag.toFixed(3);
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
  if (awaitingResult) {
    awaitingResult = false;
    yours = { id: "you", name: "You", drag: score.drag, official: null, repeats: null, points: shape };
    showBoard();
  }
}

const pen = attachPen(viewCanvas, projection, TUNNEL, outline => {
  load(outline, "Your shape");
  awaitingResult = true;
});

byId("clear", HTMLButtonElement).addEventListener("click", () => {
  awaitingResult = false;
  load(null, "Bare cargo");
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
modeButton.addEventListener("click", () => {
  showSpeed = !showSpeed;
  modeButton.setAttribute("aria-pressed", String(showSpeed));
  modeButton.textContent = showSpeed ? "Show spin" : "Show speed";
});

function frame(): void {
  const health = tunnel.health();
  if (health === "lost") {
    statusLine.textContent = "The graphics device was reset. Reload the page.";
    return;
  }
  if (health === "ok") tunnel.advanceFrame();
  paintFlow(showSpeed);
  paintOverlay(ctx, projection, TUNNEL, pen.stroke());
  report();
  requestAnimationFrame(frame);
}

byId("note", HTMLElement).textContent = exam.note + computedOn;
showBoard();
load(null, "Bare cargo");
requestAnimationFrame(frame);
