// The Design panel: the corners of the outline as handles on the canvas, exact numbers for the picked one,
// the school's guess while a corner moves, the tunnel's number once it is let go, and the history of moves.
import {
  cargoOutline, clampToBox, fromPolar, History, mirrorPartners, moveCorner, moveProblem, nudged, round3,
  sameCorners, stepLength, toPolar, type Shape, type Step, type StepSize,
} from "./edit.ts";
import { guess, picture, type Guesser } from "./school.ts";
import type { Outline, Point, Tunnel, TunnelConfig } from "./tunnel/types.ts";
import type { Projection } from "./view.ts";

/** What the panel asks of the page. */
export interface PanelHooks {
  /** Puts a finished move of the visitor's into the tunnel, under the name the step carries. */
  commit(step: Step): void;
  /** Puts a step of the history back into the tunnel, after undo, redo or a click in the list. */
  restore(step: Step): void;
}

export interface Panel {
  /** Records a shape that came from elsewhere: the pen, a row of the board, a link, the bare cargo. */
  record(shape: Shape): void;
  /** The tunnel has finished measuring `outline`. */
  measured(outline: Outline | null, drag: number): void;
  /** True while a corner is moving and the tunnel still holds the shape before the move. */
  previewing(): boolean;
  /** Whether the pointer press is on a handle; if so, the panel takes it and the pen draws nothing. */
  grab(event: PointerEvent): boolean;
  /** The ghost of the best shape, the outline, its handles and, while a corner moves, the guides. */
  paint(ctx: CanvasRenderingContext2D): void;
}

// The same colours as --ink and --you in style.css: every movable corner in the one, the picked corner and
// its mirror partner in the other.
const INK = "#17181a", PICKED = "#b4380b", PAPER = "#f3f0e8";
// How far from a handle a press still picks it, in CSS pixels: a finger covers more than a mouse pointer.
const REACH = { mouse: 10, pen: 14, touch: 22 } as const;
// Radius of a handle in CSS pixels, unpicked and picked.
const HANDLE = 3.5, HANDLE_PICKED = 5.5;
// Corners of the outline the panel offers around the bare cargo: a fifth of a diameter apart, about 10 CSS
// pixels on a laptop. More would crowd the ring; the visitor's corners then go where the shape needs them.
const START_CORNERS = 16;

function byId<T extends HTMLElement>(id: string, kind: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof kind)) throw new Error(`index.html has no #${id} of the expected kind.`);
  return element;
}

function format(value: number | null): string {
  return value === null ? "–" : value.toFixed(3);
}

/** A corner being moved: where the move started and where the corner is now. */
interface Move {
  index: number;
  /** The outline before the move: what Escape goes back to, and the rules the move has to keep. */
  before: Outline;
  outline: Outline;
  /** The pointer that holds the corner, or null for the arrow keys. */
  pointer: number | null;
  /** Pointer position minus corner position, in the tunnel, so the corner does not jump to the pointer. */
  offset: Point;
}

export function attachPanel(
  canvas: HTMLCanvasElement,
  projection: Projection,
  config: TunnelConfig,
  tunnel: Tunnel,
  guesser: Guesser | null,
  hooks: PanelHooks,
): Panel {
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
  const settleCtx = settle.getContext("2d");
  if (!settleCtx) throw new Error("The settling plot has no 2D drawing context.");

  byId("step-size", HTMLElement).textContent = "Arrow keys move the picked point by " + stepLength("plain")
    + ", with Shift by " + stepLength("coarse") + ", with Alt by " + stepLength("fine")
    + " cargo diameters. Tab picks the next point.";

  const history = new History();
  // The outline the handles show: the shape in the tunnel, or a starting outline around the bare cargo.
  let outline: Outline = cargoOutline(START_CORNERS);
  let partners: number[] | null = null;
  let picked: number | null = null;
  // Whether the visitor wants the mirror lock; it is on only while the outline is symmetric as well.
  let mirrorWanted = true;
  let move: Move | null = null;
  let guessed: number | null = null;
  // The guess waits for the next frame, so a fast pointer does not run the model a hundred times a second.
  let guessQueued = false;

  const open = () => details.open;

  /** Takes the outline of the current step for the handles, and the mirror lock that goes with it. */
  function showStep(step: Step, fresh: boolean): void {
    outline = step.outline ?? cargoOutline(START_CORNERS);
    partners = mirrorPartners(outline);
    // A shape from elsewhere starts with the lock on; after that the lock stays as the visitor set it.
    if (fresh) mirrorWanted = true;
    mirrorBox.disabled = partners === null;
    mirrorBox.checked = partners !== null && mirrorWanted;
    mirrorBox.title = partners === null ? "This outline is not symmetric about the wind axis." : "";
    if (picked !== null && picked >= outline.length) picked = null;
    guessed = guesser ? guess(guesser, picture(step.outline)) : null;
    showPoint();
    showNumbers();
    showHistory();
  }

  function lock(): number[] | null {
    return mirrorBox.checked ? partners : null;
  }

  /** Fills the fields from the picked point. A field being typed in keeps its text, unless `all`. */
  function showPoint(all = false): void {
    const corner = picked === null ? null : (move?.outline ?? outline)[picked];
    for (const field of Object.values(fields)) field.disabled = corner === null;
    if (corner === null) {
      pointName.textContent = "No point picked. Press on a point, or Tab to one.";
      for (const field of Object.values(fields)) field.value = "";
      return;
    }
    const partner = lock()?.[picked!];
    const mirrored = partner === undefined ? "" : partner === picked ? ", on the wind axis" : ", mirrored by point " + (partner + 1);
    pointName.textContent = "Point " + (picked! + 1) + " of " + outline.length + mirrored;
    const { r, theta } = toPolar(corner);
    const put = (field: HTMLInputElement, value: string) => {
      if (all || document.activeElement !== field) field.value = value;
    };
    put(fields.x, String(corner[0]));
    put(fields.y, String(corner[1]));
    put(fields.r, r.toFixed(3));
    put(fields.t, theta.toFixed(1));
  }

  function showNumbers(): void {
    guessNumber.textContent = format(guessed);
    // The tunnel's number belongs to the step on show; during a move the tunnel has not seen the shape.
    dragNumber.textContent = move ? "–" : format(history.current()?.drag ?? null);
  }

  function showHistory(): void {
    // The list is drawn again; a visitor on one of its buttons stays on the button of the same step.
    const focused = [...list.querySelectorAll("button")].findIndex(button => button === document.activeElement);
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
        const step = history.jump(index);
        if (step) restore(step);
      });
      const item = document.createElement("li");
      item.append(button);
      return item;
    });
    list.replaceChildren(...items);
    if (focused >= 0) list.querySelectorAll("button")[Math.min(focused, items.length - 1)]?.focus({ preventScroll: true });
    // The list scrolls to the current step by itself; the page around it stays where the visitor has it.
    const current = list.querySelector<HTMLElement>("[aria-current]")?.parentElement;
    if (current) {
      const top = current.offsetTop - list.offsetTop, bottom = top + current.offsetHeight;
      if (top < list.scrollTop) list.scrollTop = top;
      else if (bottom > list.scrollTop + list.clientHeight) list.scrollTop = bottom - list.clientHeight;
    }
    undoButton.disabled = history.cursor <= 0;
    redoButton.disabled = history.cursor >= history.steps.length - 1;
  }

  function restore(step: Step): void {
    cancelMove();
    say.textContent = "";
    hooks.restore(step);
    showStep(step, false);
  }

  /** The guess for the step on show, after a move that left it as it was. */
  function guessCurrent(): void {
    guessed = guesser ? guess(guesser, picture(history.current()?.outline ?? null)) : null;
  }

  function queueGuess(): void {
    if (!guesser || guessQueued) return;
    guessQueued = true;
    requestAnimationFrame(() => {
      guessQueued = false;
      if (move) {
        guessed = guess(guesser, picture(move.outline));
        guessNumber.textContent = format(guessed);
      }
    });
  }

  /**
   * Moves the corner of the move in progress to `to`, held inside the build box. Refused with a plain
   * sentence when it would break a rule the outline kept before the move began.
   */
  function moveTo(to: Point): void {
    if (!move) return;
    if (!Number.isFinite(to[0]) || !Number.isFinite(to[1])) {
      say.textContent = "That is not a place in the tunnel.";
      return;
    }
    const { point, held } = clampToBox(to, config);
    const next = moveCorner(move.outline, move.index, point, lock());
    const problem = moveProblem(move.before, next);
    if (problem) {
      say.textContent = problem + " The point stays where it was.";
      return;
    }
    say.textContent = held ? "Held at the edge of the build box." : "";
    move.outline = next;
    showPoint();
    showNumbers();
    queueGuess();
  }

  function startMove(index: number, pointer: number | null, offset: Point): void {
    picked = index;
    move = { index, before: outline, outline, pointer, offset };
    showNumbers();
  }

  /**
   * Ends the move in progress: a move that changed the outline becomes a step and goes to the tunnel.
   * Moves with the same `key` in a row are one step of the history.
   */
  function finishMove(how: string, key: string | null): void {
    const done = move;
    move = null;
    // A move that ends where it began, or that the lock held in place, is no step and no new run.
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

  /** Puts the outline back as it was before the move in progress. */
  function cancelMove(): void {
    if (!move) return;
    if (move.pointer !== null && canvas.hasPointerCapture(move.pointer)) canvas.releasePointerCapture(move.pointer);
    move = null;
    guessCurrent();
    say.textContent = "Move cancelled.";
    showPoint();
    showNumbers();
  }

  // ---- The pointer on the canvas.

  /** Canvas pixels per CSS pixel: the canvas is drawn at a fixed size and shown at the page's width. */
  const density = () => canvas.width / canvas.getBoundingClientRect().width;

  function pointerAt(event: PointerEvent): Point {
    const box = canvas.getBoundingClientRect();
    return projection.toTunnel(
      (event.clientX - box.left) * canvas.width / box.width,
      (event.clientY - box.top) * canvas.height / box.height,
    );
  }

  /** The handle nearest to the pointer within reach, or null. */
  function handleAt(event: PointerEvent): number | null {
    if (!open()) return null;
    const box = canvas.getBoundingClientRect();
    const px = (event.clientX - box.left) * canvas.width / box.width;
    const py = (event.clientY - box.top) * canvas.height / box.height;
    const kind = event.pointerType as keyof typeof REACH;
    const reach = (REACH[kind] ?? REACH.mouse) * density();
    let best: number | null = null, bestDistance = reach;
    outline.forEach((corner, index) => {
      const [cx, cy] = projection.toCanvas(corner);
      const distance = Math.hypot(cx - px, cy - py);
      if (distance <= bestDistance) {
        best = index;
        bestDistance = distance;
      }
    });
    return best;
  }

  function grab(event: PointerEvent): boolean {
    // A second finger while the first one drags: the press is taken, so the pen does not start, and ignored.
    if (move && move.pointer !== null) return true;
    const index = handleAt(event);
    if (index === null) {
      // A press beside every handle is the pen's; the pick is let go.
      if (picked !== null && !move) {
        picked = null;
        showPoint();
      }
      return false;
    }
    finishNudge();
    try {
      canvas.setPointerCapture(event.pointerId);
    } catch {
      // No capture on this device: the move still works while the pointer stays on the canvas.
    }
    const [x, y] = pointerAt(event), corner = outline[index];
    startMove(index, event.pointerId, [x - corner[0], y - corner[1]]);
    say.textContent = "";
    showPoint();
    return true;
  }

  canvas.addEventListener("pointermove", event => {
    if (move && move.pointer === event.pointerId) {
      const [x, y] = pointerAt(event);
      // A dragged point lands on the thousandth, as the pen draws.
      moveTo([round3(x - move.offset[0]), round3(y - move.offset[1])]);
      return;
    }
    if (!move && event.pointerType === "mouse") canvas.style.cursor = handleAt(event) === null ? "" : "move";
  });
  const release = (event: PointerEvent) => {
    // A drag is a step of its own, never merged with the one before.
    if (move && move.pointer === event.pointerId) finishMove("dragged", null);
  };
  canvas.addEventListener("pointerup", release);
  // The browser took the pointer away, to scroll or for a gesture: that is not a move the visitor finished.
  canvas.addEventListener("pointercancel", event => {
    if (move && move.pointer === event.pointerId) cancelMove();
  });

  // ---- The keyboard on the canvas.

  /** Nudges of one point in a row are one step of the history. */
  function finishNudge(): void {
    if (move && move.pointer === null) finishMove("nudged", "point " + move.index);
  }

  function pick(index: number): void {
    finishNudge();
    picked = index;
    say.textContent = "";
    showPoint();
  }

  canvas.addEventListener("focus", event => {
    // Only focus from the keyboard picks a point: a press on the canvas picks the point it is on, or none.
    if (!open() || picked !== null || !canvas.matches(":focus-visible")) return;
    // Coming back with Shift-Tab from further down the page picks the last point, as Tab picks the first.
    const from = event.relatedTarget;
    const fromBelow = from instanceof Node && (canvas.compareDocumentPosition(from) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
    pick(fromBelow ? outline.length - 1 : 0);
  });
  canvas.addEventListener("blur", finishNudge);

  const ARROWS: Record<string, Point> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };

  canvas.addEventListener("keydown", event => {
    // While the pointer drags a point the keyboard picks and moves nothing; Escape is heard by the page.
    if (!open() || (move !== null && move.pointer !== null)) return;
    if (event.key === "Escape") {
      // A move is cancelled by the listener on the whole page; without one, Escape lets the point go.
      if (!move && picked !== null) {
        picked = null;
        say.textContent = "";
        showPoint();
      }
      return;
    }
    if (event.key === "Tab") {
      const next = picked === null ? (event.shiftKey ? outline.length - 1 : 0) : picked + (event.shiftKey ? -1 : 1);
      // Past the first or the last point, Tab leaves the canvas as it would anywhere else.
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
    // Alt with an arrow is the browser's back and forward; held here, it is the fine step.
    event.preventDefault();
    const size: StepSize = event.shiftKey ? "coarse" : event.altKey ? "fine" : "plain";
    if (!move) startMove(picked, null, [0, 0]);
    const corner = move!.outline[picked];
    moveTo([nudged(corner[0], arrow[0], size), nudged(corner[1], arrow[1], size)]);
  });
  canvas.addEventListener("keyup", event => {
    if (event.key in ARROWS) finishNudge();
  });

  // ---- Exact numbers.

  function typed(field: HTMLInputElement): void {
    if (picked === null) return;
    // A point held by the pointer belongs to the drag until it is let go or cancelled.
    if (move && move.pointer !== null) {
      say.textContent = "Let go of the point first.";
      showPoint(true);
      return;
    }
    finishNudge();
    const corner = outline[picked];
    const value = Number(field.value);
    if (field.value.trim() === "" || !Number.isFinite(value)) {
      say.textContent = "That is not a number.";
      showPoint(true);
      return;
    }
    let to: Point;
    if (field === fields.x) to = [round3(value), corner[1]];
    else if (field === fields.y) to = [corner[0], round3(value)];
    else {
      const { r, theta } = toPolar(corner);
      to = field === fields.r ? fromPolar(Math.max(0, value), theta) : fromPolar(r, value);
    }
    startMove(picked, null, [0, 0]);
    moveTo(to);
    // Typing is one deliberate step, never merged with the nudges before it.
    finishMove("set", null);
    // The field shows what the point holds now: the rounded value, or the old one after a refusal.
    showPoint(true);
  }
  for (const field of Object.values(fields)) {
    field.addEventListener("change", () => typed(field));
    field.addEventListener("keydown", event => {
      if (event.key === "Escape") {
        say.textContent = "";
        field.blur();
        showPoint();
      }
    });
  }

  mirrorBox.addEventListener("change", () => {
    mirrorWanted = mirrorBox.checked;
    showPoint();
  });

  // ---- Undo and redo.

  function undo(): void {
    if (move) cancelMove();
    const step = history.undo();
    if (step) restore(step);
  }
  function redo(): void {
    if (move) cancelMove();
    const step = history.redo();
    if (step) restore(step);
  }
  undoButton.addEventListener("click", undo);
  redoButton.addEventListener("click", redo);
  document.addEventListener("keydown", event => {
    if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "z" && event.key.toLowerCase() !== "y") return;
    // A number field has its own undo for what is typed in it.
    if (event.target instanceof HTMLInputElement && event.target.type !== "checkbox") return;
    event.preventDefault();
    if (event.key.toLowerCase() === "y" || event.shiftKey) redo();
    else undo();
  });

  // Escape anywhere on the page cancels a move in progress: the focus need not be on the canvas mid-drag.
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && move) cancelMove();
  });

  details.addEventListener("toggle", () => {
    canvas.tabIndex = open() ? 0 : -1;
    if (!open()) {
      cancelMove();
      picked = null;
      showPoint();
    }
  });
  canvas.tabIndex = open() ? 0 : -1;

  // ---- The settling plot.

  function plot(): void {
    const { width, height } = settle;
    settleCtx!.clearRect(0, 0, width, height);
    const have = Math.floor(tunnel.time() / tunnel.stepsPerSample);
    const total = Math.floor(tunnel.steps / tunnel.stepsPerSample);
    // During a move the tunnel still runs the shape before it: its curve is not this shape's.
    if (move || have < 2) return;
    // Two lines, one point per pixel column. Faint: the drag over the last fortieth of the run, which
    // swings with the vortices the body sheds. Bold, from the middle of the run, where the number's
    // averaging starts: the plain mean since then. The number itself cuts its average at whole shedding
    // periods, so the bold line ends close to the dashed one, not always on it.
    // The first tenth is the flow starting up, far above where it settles: it would squash the rest.
    const from = Math.floor(total / 10), half = Math.floor(total / 2);
    const perColumn = (total - from) / width;
    const span = Math.max(1, Math.round(total / 40));
    const recent: number[] = [], settled: (number | null)[] = [];
    let sinceHalf = 0, counted = 0, next = half;
    for (let column = 0; column < width; column++) {
      const end = Math.min(have, from + Math.floor((column + 1) * perColumn));
      if (end <= from + Math.floor(column * perColumn)) break;
      const start = Math.max(0, end - span);
      let sum = 0;
      for (let i = start; i < end; i++) sum += tunnel.dragSamples[i];
      for (; next < end; next++, counted++) sinceHalf += tunnel.dragSamples[next];
      // An unstable run leaves numbers that are not numbers: nothing is drawn for it.
      if (!Number.isFinite(sum) || !Number.isFinite(sinceHalf)) return;
      recent.push(sum / (end - start));
      // A mean of a few samples swings as much as the faint line; the bold one starts once it holds a span.
      settled.push(counted >= span ? sinceHalf / counted : null);
    }
    if (recent.length < 2) return;
    // The scale holds both lines and the measured number, so none of them leaves the plot.
    const drag = history.current()?.drag ?? null;
    const drawn = [...recent, ...settled.filter((value): value is number => value !== null)];
    if (drag !== null) drawn.push(drag);
    let low = Math.min(...drawn), high = Math.max(...drawn);
    const pad = Math.max(0.02, 0.1 * (high - low));
    low -= pad;
    high += pad;
    const yOf = (v: number) => height - (v - low) / (high - low) * height;
    // The drag is the mean over the second half of the run: that part is shaded.
    settleCtx!.fillStyle = "rgba(23,24,26,0.06)";
    settleCtx!.fillRect((half - from) / perColumn, 0, width, height);
    const line = (values: (number | null)[], style: string, lineWidth: number) => {
      settleCtx!.beginPath();
      let drawing = false;
      values.forEach((value, column) => {
        if (value === null) return;
        if (drawing) settleCtx!.lineTo(column + 0.5, yOf(value));
        else settleCtx!.moveTo(column + 0.5, yOf(value));
        drawing = true;
      });
      settleCtx!.lineWidth = lineWidth;
      settleCtx!.strokeStyle = style;
      settleCtx!.stroke();
    };
    line(recent, "rgba(23,24,26,0.3)", 1.5);
    line(settled, INK, 3);
    if (drag !== null) {
      settleCtx!.setLineDash([6, 5]);
      settleCtx!.strokeStyle = PICKED;
      settleCtx!.beginPath();
      settleCtx!.moveTo(0, yOf(drag));
      settleCtx!.lineTo(width, yOf(drag));
      settleCtx!.stroke();
      settleCtx!.setLineDash([]);
    }
  }

  // ---- Painting on the tunnel canvas.

  function trace(ctx: CanvasRenderingContext2D, corners: Outline): void {
    ctx.beginPath();
    corners.forEach((corner, index) => {
      const [x, y] = projection.toCanvas(corner);
      if (index) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
    });
    ctx.closePath();
  }

  function paint(ctx: CanvasRenderingContext2D): void {
    plot();
    if (!open()) return;
    const scale = density();
    const shown = move?.outline ?? outline;

    const best = history.best();
    if (best && !sameCorners(best.outline, shown)) {
      trace(ctx, best.outline);
      ctx.setLineDash([4 * scale, 4 * scale]);
      ctx.lineWidth = 1.2 * scale;
      ctx.strokeStyle = "rgba(23,24,26,0.38)";
      ctx.stroke();
      ctx.setLineDash([]);
      const right = best.outline.reduce((far, corner) => corner[0] > far[0] ? corner : far);
      const [lx, ly] = projection.toCanvas(right);
      ctx.fillStyle = "rgba(23,24,26,0.6)";
      ctx.font = `${Math.round(11 * scale)}px ui-sans-serif, Segoe UI, sans-serif`;
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      ctx.fillText("your best " + best.drag.toFixed(3), lx + 6 * scale, ly);
    }

    if (move) {
      // Guides while a corner moves: the wind axis the mirror works about, and the line to the cargo centre.
      const [ax, ay] = projection.toCanvas([config.xMin, 0]);
      const [bx] = projection.toCanvas([config.xMax, 0]);
      const [cx, cy] = projection.toCanvas([0, 0]);
      const [px, py] = projection.toCanvas(move.outline[move.index]);
      ctx.setLineDash([2 * scale, 4 * scale]);
      ctx.lineWidth = scale;
      ctx.strokeStyle = "rgba(23,24,26,0.45)";
      ctx.beginPath();
      if (lock()) {
        ctx.moveTo(ax, ay);
        ctx.lineTo(bx, ay);
      }
      ctx.moveTo(cx, cy);
      ctx.lineTo(px, py);
      ctx.stroke();
      ctx.setLineDash([]);
    }

    trace(ctx, shown);
    ctx.lineWidth = 1.5 * scale;
    ctx.strokeStyle = INK;
    ctx.stroke();

    const partner = picked === null ? undefined : lock()?.[picked];
    shown.forEach((corner, index) => {
      if (index === picked || index === partner) return;
      const [x, y] = projection.toCanvas(corner);
      ctx.beginPath();
      ctx.arc(x, y, HANDLE * scale, 0, 2 * Math.PI);
      ctx.fillStyle = PAPER;
      ctx.fill();
      ctx.lineWidth = 1.2 * scale;
      ctx.strokeStyle = INK;
      ctx.stroke();
    });
    // The picked corner and its mirror partner last, on top, in the other colour.
    for (const index of [partner, picked]) {
      if (index === undefined || index === null) continue;
      const [x, y] = projection.toCanvas(shown[index]);
      ctx.beginPath();
      ctx.arc(x, y, HANDLE_PICKED * scale, 0, 2 * Math.PI);
      ctx.fillStyle = index === picked ? PICKED : PAPER;
      ctx.fill();
      ctx.lineWidth = 2 * scale;
      ctx.strokeStyle = PICKED;
      ctx.stroke();
    }
  }

  return {
    record(shape) {
      cancelMove();
      const step = history.push(shape, performance.now());
      picked = null;
      say.textContent = "";
      showStep(step, true);
    },
    measured(measuredOutline, drag) {
      const step = history.current();
      if (!step || step.outline !== measuredOutline) return;
      history.measured(step, drag);
      showNumbers();
      showHistory();
    },
    previewing: () => move !== null && !sameCorners(move.outline, move.before),
    grab,
    paint,
  };
}
