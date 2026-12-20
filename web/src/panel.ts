// The Design panel: the corners of the outline as handles on the canvas, exact numbers for the picked one,
// the school's guess while a corner moves, the tunnel's number once it is let go, and the history of moves.
// Also starting shapes, snapping while Ctrl is held, and the guesser's hint of where to push.
import {
  cargoOutline, clampToBox, fromPolar, History, mirrorPartners, moveCorner, moveProblem, nudged, round3,
  sameCorners, smoothOutline, stepLength, toPolar, type Shape, type Step, type StepSize,
} from "./edit.ts";
import { outwardNormals, shade, type Push } from "./hint.ts";
import type { HintAnswer, HintRequest } from "./hint.worker.ts";
import { guess, picture, type Guesser } from "./school.ts";
import { AIRFOIL_RANGE, startShape, type Airfoil, type StartKind } from "./shapes.ts";
import { CLEARANCE_RADIUS, gridStep, SNAP_PIXELS, snapPoint, type Snapped } from "./snap.ts";
import type { Outline, Point, Tunnel, TunnelConfig } from "./tunnel/types.ts";
import type { Projection } from "./view.ts";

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

// The same colours as --ink and --you in style.css: every movable corner in the one, the picked corner and
// its mirror partner in the other.
const INK = "#141619", PICKED = "#b4380b", PAPER = "#faf8f5";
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
  /** The guesser's numbers as guesser.bin holds them, for the worker of the hint. */
  weights: Float32Array | null,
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
  // An airfoil a slider is shaping, before the slider is let go: drawn and guessed, not yet in the tunnel.
  let preview: Outline | null = null;
  // What the dragged corner snapped to, while Ctrl is held: the guides drawn for it.
  let snapped: Snapped | null = null;
  // The last pointer position of a drag, so that pressing or letting go of Ctrl snaps at once.
  let lastDrag: { clientX: number; clientY: number } | null = null;
  // The worker that asks the guesser, made the first time the hint is turned on: off, it costs nothing.
  let worker: Worker | null = null;
  let hintJob = 0;
  // The outline the hints belong to, and its lock: a corner moved with its partner changes the drag more.
  let hintFor: { outline: Outline; partners: number[] | null } | null = null;
  // Per corner, what the guesser says about pushing it; undefined until the worker has said.
  let hints: (Push | null | undefined)[] = [];

  let handlesMode = false;
  const open = () => details.open || handlesMode;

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
    const hint = shownHints()?.[picked!];
    const change = hint ? hint.slope * stepLength("plain") : 0;
    const push = hint
      ? ". The guesser: out by " + stepLength("plain") + " changes the drag by " + (change >= 0 ? "+" : "") + change.toFixed(4)
      : "";
    pointName.textContent = "Point " + (picked! + 1) + " of " + outline.length + mirrored + push;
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
    dragNumber.textContent = move || preview ? "–" : format(history.current()?.drag ?? null);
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
    hooks.onHistoryChange?.({
      canUndo: history.cursor > 0,
      canRedo: history.cursor < history.steps.length - 1,
    });
  }

  function restore(step: Step): void {
    cancelMove();
    preview = null;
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
      const shown = move?.outline ?? preview;
      if (shown) {
        guessed = guess(guesser, picture(shown));
        guessNumber.textContent = format(guessed);
      }
    });
  }

  /**
   * Moves the corner of the move in progress to `to`, held inside the build box. Refused with a plain
   * sentence when it would break a rule the outline kept before the move began.
   */
  function moveTo(to: Point): boolean {
    if (!move) return false;
    if (!Number.isFinite(to[0]) || !Number.isFinite(to[1])) {
      say.textContent = "That is not a place in the tunnel.";
      return false;
    }
    const { point, held } = clampToBox(to, config);
    const next = moveCorner(move.outline, move.index, point, lock());
    const problem = moveProblem(move.before, next);
    if (problem) {
      say.textContent = problem + " The point stays where it was.";
      return false;
    }
    say.textContent = held ? "Held at the edge of the build box." : "";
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

  /**
   * Ends the move in progress: a move that changed the outline becomes a step and goes to the tunnel.
   * Moves with the same `key` in a row are one step of the history.
   */
  function finishMove(how: string, key: string | null): void {
    const done = move;
    move = null;
    snapped = null;
    lastDrag = null;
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
    snapped = null;
    lastDrag = null;
    guessCurrent();
    say.textContent = "Move cancelled.";
    showPoint();
    showNumbers();
  }

  // ---- The pointer on the canvas.

  /** Canvas pixels per CSS pixel: the canvas is drawn at a fixed size and shown at the page's width. */
  const density = () => canvas.width / canvas.getBoundingClientRect().width;

  function pointerAt(event: { clientX: number; clientY: number }): Point {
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
      dragTo(event, event.ctrlKey || event.metaKey);
      return;
    }
    if (!move && event.pointerType === "mouse") canvas.style.cursor = handleAt(event) === null ? "" : "move";
  });
  /** Moves the dragged corner under the pointer; with `snap`, onto a grid line or the clearance circle near it. */
  function dragTo(at: { clientX: number; clientY: number }, snap: boolean): void {
    if (!move) return;
    lastDrag = at;
    const [x, y] = pointerAt(at);
    // A dragged point lands on the thousandth, as the pen draws.
    const target: Point = [round3(x - move.offset[0]), round3(y - move.offset[1])];
    if (!snap) {
      snapped = null;
      moveTo(target);
      return;
    }
    // Near is near on the screen: the same few pixels on a phone as on a wide monitor.
    const pixels = projection.scale / density();
    const result = snapPoint(target, gridStep(pixels), SNAP_PIXELS / pixels);
    moveTo(result.point);
    // The guides mark only what the point reached: a refused move, the box or the mirror lock (which keeps a
    // point on the axis there) can leave it off the line or the circle it was snapped to.
    const [ax, ay] = move.outline[move.index];
    snapped = {
      ...result,
      x: ax === result.x ? result.x : null,
      y: ay === result.y ? result.y : null,
      circle: result.circle && ax === result.point[0] && ay === result.point[1],
    };
  }

  // Pressing or letting go of Ctrl mid-drag snaps, or frees, the point where the pointer is.
  const snapKey = (event: KeyboardEvent) => {
    if ((event.key === "Control" || event.key === "Meta") && move && move.pointer !== null && lastDrag) {
      dragTo(lastDrag, event.ctrlKey || event.metaKey);
    }
  };
  document.addEventListener("keydown", snapKey);
  document.addEventListener("keyup", snapKey);

  const release = (event: PointerEvent) => {
    // A drag is a step of its own, never merged with the one before.
    if (move && move.pointer === event.pointerId) {
      if (typeof canvas.hasPointerCapture === "function" && canvas.hasPointerCapture(event.pointerId)) {
        try {
          canvas.releasePointerCapture(event.pointerId);
        } catch {
          // Ignore release errors when capture has already ended.
        }
      }
      finishMove("dragged", null);
    }
  };
  canvas.addEventListener("pointerup", release);
  // The browser took the pointer away, to scroll or for a gesture: that is not a move the visitor finished.
  const abortPointer = (event: PointerEvent) => {
    if (move && move.pointer === event.pointerId) cancelMove();
  };
  canvas.addEventListener("pointercancel", abortPointer);
  canvas.addEventListener("lostpointercapture", abortPointer);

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

  // ---- Starting shapes.

  // The sliders count in whole percent of the chord, and the camber's place in tenths: every setting has a
  // four-digit NACA name, as the sections in the books do.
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

  /** "NACA 2430": camber in percent, its place in tenths, thickness in percent. No camber has no place. */
  function nacaName({ thickness, camber, camberAt }: Airfoil): string {
    const m = Math.round(camber * PERCENT), p = Math.round(camberAt * 10);
    return "NACA " + (m === 0 ? "00" : String(m) + p) + String(Math.round(thickness * PERCENT)).padStart(2, "0");
  }

  function showSliders(): void {
    const f = foil();
    sliderValues.thickness.value = Math.round(f.thickness * PERCENT) + " %";
    sliderValues.camber.value = Math.round(f.camber * PERCENT) + " %";
    sliderValues.camberAt.value = Math.round(f.camberAt * PERCENT) + " %";
    // Without camber its place means nothing.
    sliders.camberAt.disabled = f.camber === 0;
    starts.airfoil.textContent = nacaName(f);
  }
  showSliders();

  /** Puts a starting shape on show as one step of the history. Slider steps in a row merge under `key`. */
  function startFrom(kind: StartKind, key: string | null): void {
    cancelMove();
    preview = null;
    const label = kind === "airfoil" ? "started from " + nacaName(foil()) : "started from " + (kind === "ellipse" ? "an " : "a ") + kind;
    const step = history.push(
      { outline: startShape(kind, foil()), name: "Your shape", label, own: true, entry: "You" },
      performance.now(),
      key,
    );
    picked = null;
    say.textContent = "";
    hooks.commit(step);
    showStep(step, true);
  }

  for (const kind of Object.keys(starts) as StartKind[]) starts[kind].addEventListener("click", () => startFrom(kind, null));
  for (const [name, slider] of Object.entries(sliders)) {
    // While the slider moves the airfoil is drawn and guessed; let go, it goes into the tunnel.
    slider.addEventListener("input", () => {
      cancelMove();
      // The airfoil may have fewer corners than the shape whose corner was picked.
      picked = null;
      showPoint();
      showSliders();
      preview = startShape("airfoil", foil());
      showNumbers();
      queueGuess();
    });
    // Steps of one slider in a row are one step; another slider starts a new one.
    slider.addEventListener("change", () => startFrom("airfoil", "airfoil " + name));
  }

  // ---- Where to push.

  pushBox.disabled = weights === null;
  if (weights === null) pushBox.title = "The school's guesser did not load.";

  function showHint(): void {
    const known = hints.filter(value => value !== undefined).length;
    pushSay.textContent = known < hints.length
      ? "Asking the school's guesser about point " + (known + 1) + " of " + hints.length + "."
      : "From the school's guesser, not the tunnel. The darker a point, the more pushing it changes the guessed"
        + " drag; arrows on the strongest quarter point the way that lowers it.";
  }

  /** Asks the worker about the outline on show, once per outline and lock. */
  function requestHint(): void {
    if (!pushBox.checked || !worker || move || preview) return;
    const partners = lock();
    if (hintFor && hintFor.outline === outline && hintFor.partners === partners) return;
    hintFor = { outline, partners };
    hints = outline.map(() => undefined);
    worker.postMessage({ job: ++hintJob, outline, partners, config } satisfies HintRequest);
    showHint();
  }

  pushBox.addEventListener("change", () => {
    pushKey.hidden = !pushBox.checked;
    if (pushBox.checked && !worker && weights) {
      worker = new Worker(new URL("./hint.worker.ts", import.meta.url), { type: "module" });
      worker.postMessage({ weights } satisfies HintRequest);
      worker.addEventListener("message", (event: MessageEvent<HintAnswer>) => {
        const { job, index, value } = event.data;
        if (job !== hintJob) return;
        hints[index] = value;
        showHint();
        if (index === picked) showPoint();
      });
    }
    if (!pushBox.checked && worker) {
      // An empty outline ends the job the worker is on.
      worker.postMessage({ job: ++hintJob, outline: [], partners: null, config } satisfies HintRequest);
      hintFor = null;
      hints = [];
    }
    showPoint();
  });

  /** The hints of the outline on show, when they are its own and nothing is moving. */
  function shownHints(): (Push | null | undefined)[] | null {
    return pushBox.checked && !move && !preview && hintFor?.outline === outline && hintFor.partners === lock() ? hints : null;
  }

  // ---- The settling plot.

  function plot(): void {
    const { width, height } = settle;
    settleCtx!.clearRect(0, 0, width, height);
    const have = Math.floor(tunnel.time() / tunnel.stepsPerSample);
    const total = Math.floor(tunnel.steps / tunnel.stepsPerSample);
    // During a move the tunnel still runs the shape before it: its curve is not this shape's.
    if (move || preview || have < 2) return;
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

  /** The grid and the clearance circle while Ctrl snaps a dragged corner; what it snapped to, darker. */
  function paintSnap(ctx: CanvasRenderingContext2D, scale: number): void {
    if (!snapped) return;
    const step = gridStep(projection.scale / scale);
    const [left, top] = projection.toCanvas([config.xMin, config.yMax]);
    const [right, bottom] = projection.toCanvas([config.xMax, -config.yMax]);
    const faint = "rgba(23,24,26,0.12)", strong = "rgba(180,56,11,0.75)";
    ctx.lineWidth = scale;
    for (let x = Math.ceil(config.xMin / step) * step; x <= config.xMax + 1e-9; x += step) {
      const [cx] = projection.toCanvas([x, 0]);
      ctx.strokeStyle = snapped.x !== null && Math.abs(snapped.x - x) < 1e-9 ? strong : faint;
      ctx.beginPath();
      ctx.moveTo(cx, top);
      ctx.lineTo(cx, bottom);
      ctx.stroke();
    }
    for (let y = Math.ceil(-config.yMax / step) * step; y <= config.yMax + 1e-9; y += step) {
      const [, cy] = projection.toCanvas([0, y]);
      ctx.strokeStyle = snapped.y !== null && Math.abs(snapped.y - y) < 1e-9 ? strong : faint;
      ctx.beginPath();
      ctx.moveTo(left, cy);
      ctx.lineTo(right, cy);
      ctx.stroke();
    }
    const [cx, cy] = projection.toCanvas([0, 0]);
    ctx.setLineDash([3 * scale, 3 * scale]);
    ctx.strokeStyle = snapped.circle ? strong : "rgba(23,24,26,0.35)";
    ctx.beginPath();
    ctx.arc(cx, cy, CLEARANCE_RADIUS * projection.scale, 0, 2 * Math.PI);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  function paint(ctx: CanvasRenderingContext2D): void {
    plot();
    if (!open()) return;
    requestHint();
    const scale = density();
    const shown = move?.outline ?? preview ?? outline;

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

    paintSnap(ctx, scale);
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
    const hinted = shownHints();
    const sizes = (hinted ?? []).map(value => value ? Math.abs(value.slope) : 0);
    const largest = Math.max(0, ...sizes);
    // The strongest quarter of the points gets an arrow: few enough to read at a glance.
    const strong = [...sizes].sort((a, b) => b - a)[Math.max(0, Math.floor(sizes.length / 4) - 1)] ?? Infinity;
    if (hinted && largest > 0) paintArrows(ctx, shown, hinted, strong, scale);
    shown.forEach((corner, index) => {
      if (index === picked || index === partner) return;
      const [x, y] = projection.toCanvas(corner);
      ctx.beginPath();
      ctx.arc(x, y, HANDLE * scale, 0, 2 * Math.PI);
      ctx.fillStyle = hinted && largest > 0 ? shade(sizes[index] / largest) : PAPER;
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

  /** Short arrows from the strongest points, the way a push lowers the guessed drag, where that way is open. */
  function paintArrows(
    ctx: CanvasRenderingContext2D, shown: Outline, hinted: (Push | null | undefined)[], strong: number, scale: number,
  ): void {
    const normals = outwardNormals(shown);
    ctx.beginPath();
    hinted.forEach((value, index) => {
      const normal = normals[index];
      if (!value || value.slope === 0 || Math.abs(value.slope) < strong || !normal) return;
      // Out of the shape where pushing out lowers the drag, into it where pulling in does; no arrow where
      // that way would break a rule the shape keeps.
      const way = value.slope < 0 ? 1 : -1;
      if (!(way > 0 ? value.out : value.in)) return;
      // The canvas's y runs down, the tunnel's up.
      const dx = way * normal[0], dy = -way * normal[1];
      const [x, y] = projection.toCanvas(shown[index]);
      const from = (HANDLE + 2) * scale, to = from + 12 * scale, head = 4 * scale;
      const tipX = x + dx * to, tipY = y + dy * to;
      ctx.moveTo(x + dx * from, y + dy * from);
      ctx.lineTo(tipX, tipY);
      ctx.moveTo(tipX - head * (dx - 0.6 * dy), tipY - head * (dy + 0.6 * dx));
      ctx.lineTo(tipX, tipY);
      ctx.lineTo(tipX - head * (dx + 0.6 * dy), tipY - head * (dy - 0.6 * dx));
    });
    // Ink on a rim of paper: an arrow into the shape lies on the dark body, one out of it on the flow.
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineWidth = 4 * scale;
    ctx.strokeStyle = PAPER;
    ctx.stroke();
    ctx.lineWidth = 1.5 * scale;
    ctx.strokeStyle = INK;
    ctx.stroke();
    ctx.lineCap = "butt";
    ctx.lineJoin = "miter";
  }

  function smooth(): boolean {
    cancelMove();
    preview = null;
    const current = history.current();
    const targetOutline = current?.outline ?? null;
    if (!targetOutline) return false;
    const res = smoothOutline(targetOutline, config, lock(), 0.3);
    if (!res.changed) {
      say.textContent = "Already smooth within the cargo and box rules.";
      return false;
    }
    const step = history.push(
      { outline: res.outline, name: "Your shape", label: "smoothed outline", own: true, entry: "You" },
      performance.now(),
      null,
    );
    picked = null;
    say.textContent = "Smoothed outline.";
    hooks.commit(step);
    showStep(step, false);
    return true;
  }

  function setHandlesMode(on: boolean): void {
    handlesMode = on;
    canvas.tabIndex = open() ? 0 : -1;
    if (!open()) {
      cancelMove();
      picked = null;
      showPoint();
    }
  }

  return {
    record(shape) {
      cancelMove();
      preview = null;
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
    previewing: () => preview !== null || (move !== null && !sameCorners(move.outline, move.before)),
    best: () => history.best(),
    grab,
    cancel: cancelMove,
    setHandlesMode,
    handlesVisible: open,
    undo,
    redo,
    smooth,
    paint,
  };
}
