// The table of entries, least drag first.
import type { Outline } from "./tunnel/types.ts";

/** The referee's score of a shape. */
export interface Official {
  /** Mean drag over the referee's positions of the body on the grid. */
  drag: number;
  /** Largest minus smallest drag among those positions. */
  spread: number;
}

/** How a designer did over all its attempts at the exam. */
export interface Repeats {
  attempts: number;
  /** Lowest official drag among those attempts. */
  best: number;
}

export interface Entry {
  id: string;
  name: string;
  /** Drag in the quick tunnel of this page. */
  drag: number;
  /** Null for a shape the visitor has just drawn: the referee has not seen it. */
  official: Official | null;
  /** Null for the bare cargo and for the visitor's shape, which sat no exam. */
  repeats: Repeats | null;
  /** Null for the bare cargo. */
  points: Outline | null;
  /** True for an entry of the open board, sat by someone else (DECISIONS.md, entry 34). */
  open?: boolean;
}

export interface BoardOptions {
  /** Entry id currently loaded in the tunnel, highlighted on the table. */
  activeId?: string | null;
  /** Lowest practice drag the visitor has measured on a shape of their own, or null before their first run. */
  bestOwnDrag?: number | null;
  /** When false, collapses long leaderboards to top entries plus bare cargo, active, and visitor rows. */
  expanded?: boolean;
  /** Container for the "Show all / Show top" toggle button. */
  foot?: HTMLElement;
  /** Called when the visitor toggles full vs compact leaderboard view. */
  onToggleExpand?: () => void;
}

const COMPACT_TOP = 12;

/**
 * Whether a leaderboard row's outline is unlocked to view. Bare cargo and the visitor's own row are always
 * visible; every other designer unlocks once the visitor has measured an own shape with drag <= its drag.
 */
export function isUnlocked(
  entry: Entry,
  bare: Entry,
  yours: Entry | null,
  bestOwnDrag: number | null,
): boolean {
  if (entry === bare || entry === yours) return true;
  return bestOwnDrag !== null && bestOwnDrag <= entry.drag;
}

/** Counts unlocked non-bare designers and identifies the easiest still-locked designer right ahead. */
export function unlockSummary(
  entries: readonly Entry[],
  bare: Entry,
  bestOwnDrag: number | null,
): { unlocked: number; total: number; next: Entry | null } {
  const designers = entries.filter(entry => entry !== bare);
  let unlocked = 0;
  let next: Entry | null = null;
  for (const entry of designers) {
    if (bestOwnDrag !== null && bestOwnDrag <= entry.drag) {
      unlocked++;
    } else if (!next || entry.drag > next.drag) {
      next = entry;
    }
  }
  return { unlocked, total: designers.length, next };
}

/**
 * Fills the table body. `yours` is the visitor's own shape, highlighted among the entries.
 * `bare` is the entry of the cargo alone, which every drag is compared with.
 */
export function renderBoard(
  body: HTMLElement,
  entries: readonly Entry[],
  yours: Entry | null,
  bare: Entry,
  onShow: (entry: Entry) => void,
  options: BoardOptions = {},
): void {
  const { activeId = null, bestOwnDrag = null, expanded = true, foot, onToggleExpand } = options;
  const ranked = yours ? [...entries, yours] : [...entries];
  ranked.sort((a, b) => a.drag - b.drag);

  const canCollapse = Boolean(foot && onToggleExpand && ranked.length > COMPACT_TOP + 2);
  const visible = canCollapse && !expanded
    ? ranked.filter((entry, index) => (
      index < COMPACT_TOP || entry === bare || entry === yours || entry.id === activeId
    ))
    : ranked;

  const focusedShowId = document.activeElement instanceof HTMLButtonElement && body.contains(document.activeElement)
    ? document.activeElement.dataset.entryId ?? null
    : null;
  const focusedToggle = Boolean(
    foot && document.activeElement instanceof HTMLButtonElement && foot.contains(document.activeElement),
  );

  body.replaceChildren(...visible.map(entry => {
    // Whole per cent, so a shape within half a per cent of the cargo reads "0 %" and not "−0 %".
    const change = Math.round(100 * (entry.drag / bare.drag - 1));
    const sign = change > 0 ? "+" : change < 0 ? "−" : "";
    const versusCargo = entry === bare ? "baseline" : sign + Math.abs(change) + " %";
    const deltaClass = entry === bare
      ? "g baseline"
      : change < 0 ? "g better" : change > 0 ? "g worse" : "g";

    const unlocked = isUnlocked(entry, bare, yours, bestOwnDrag);
    const isActive = unlocked && activeId !== null && entry.id === activeId;
    const show = document.createElement("button");
    show.dataset.entryId = entry.id;
    if (unlocked) {
      show.textContent = isActive ? "showing" : "show";
      if (isActive) show.setAttribute("aria-pressed", "true");
      show.addEventListener("click", () => onShow(entry));
    } else {
      show.className = "locked-btn";
      show.disabled = true;
      show.textContent = "locked";
      show.title = `Beat ${entry.drag.toFixed(3)} in this tunnel to unlock this shape`;
      show.setAttribute("aria-label", `Locked: beat ${entry.drag.toFixed(3)} to unlock ${entry.name}`);
    }

    const row = document.createElement("tr");
    if (entry === yours) row.classList.add("you");
    if (entry === bare) row.classList.add("bare");
    if (!unlocked) row.classList.add("locked");
    if (isActive) {
      row.classList.add("active");
      row.setAttribute("aria-current", "true");
    }
    // Half the spread: how far one position of the body on the grid lies from the mean at most.
    const official = entry.official
      ? entry.official.drag.toFixed(3) + " ±" + (entry.official.spread / 2).toFixed(3)
      : "";
    const best = entry.repeats ? entry.repeats.best.toFixed(3) + " of " + entry.repeats.attempts : "";
    row.append(
      cell(entry.name), cell(entry.drag.toFixed(3), "d"), cell(official, "d"), cell(best, "d"),
      cell(versusCargo, deltaClass), cell(show),
    );
    return row;
  }));

  if (focusedShowId !== null) {
    const replacement = [...body.querySelectorAll<HTMLButtonElement>("button[data-entry-id]")]
      .find(button => button.dataset.entryId === focusedShowId);
    replacement?.focus({ preventScroll: true });
  }

  if (foot) {
    const { unlocked, total, next } = unlockSummary(entries, bare, bestOwnDrag);
    const note = document.createElement("span");
    note.className = "small board-unlock-note";
    note.textContent = next
      ? `${unlocked} of ${total} shapes unlocked · next: ${next.name} (${next.drag.toFixed(3)})`
      : `All ${total} designer shapes unlocked`;

    if (canCollapse && onToggleExpand) {
      const toggle = document.createElement("button");
      toggle.className = "board-toggle";
      toggle.textContent = expanded
        ? `Show top ${COMPACT_TOP}`
        : `Show all ${ranked.length} rows (${ranked.length - visible.length} more)`;
      toggle.addEventListener("click", onToggleExpand);
      foot.replaceChildren(toggle, note);
      if (focusedToggle) toggle.focus({ preventScroll: true });
    } else {
      foot.replaceChildren(note);
    }
  }
}

function cell(content: string | HTMLElement, className?: string): HTMLTableCellElement {
  const td = document.createElement("td");
  if (className) td.className = className;
  td.append(content);
  return td;
}
