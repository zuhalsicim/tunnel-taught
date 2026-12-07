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
  /** When false, collapses long leaderboards to top entries plus bare cargo, active, and visitor rows. */
  expanded?: boolean;
  /** Container for the "Show all / Show top" toggle button. */
  foot?: HTMLElement;
  /** Called when the visitor toggles full vs compact leaderboard view. */
  onToggleExpand?: () => void;
}

const COMPACT_TOP = 12;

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
  const { activeId = null, expanded = true, foot, onToggleExpand } = options;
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

    const isActive = activeId !== null && entry.id === activeId;
    const show = document.createElement("button");
    show.dataset.entryId = entry.id;
    show.textContent = isActive ? "showing" : "show";
    if (isActive) show.setAttribute("aria-pressed", "true");
    show.addEventListener("click", () => onShow(entry));

    const row = document.createElement("tr");
    if (entry === yours) row.classList.add("you");
    if (entry === bare) row.classList.add("bare");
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
    if (canCollapse && onToggleExpand) {
      const toggle = document.createElement("button");
      toggle.className = "board-toggle";
      toggle.textContent = expanded
        ? `Show top ${COMPACT_TOP}`
        : `Show all ${ranked.length} rows (${ranked.length - visible.length} more)`;
      toggle.addEventListener("click", onToggleExpand);
      foot.replaceChildren(toggle);
      if (focusedToggle) toggle.focus({ preventScroll: true });
    } else {
      foot.replaceChildren();
    }
  }
}

function cell(content: string | HTMLElement, className?: string): HTMLTableCellElement {
  const td = document.createElement("td");
  if (className) td.className = className;
  td.append(content);
  return td;
}
