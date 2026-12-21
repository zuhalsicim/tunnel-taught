// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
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

export type BoardFilter = "all" | "beaten" | "locked";

export interface BoardOptions {
  /** Entry id currently loaded in the tunnel, highlighted on the table. */
  activeId?: string | null;
  /** Lowest practice drag the visitor has measured on a shape of their own, or null before their first run. */
  bestOwnDrag?: number | null;
  /** Active filter tab: all rows, beaten/unlocked designers, or still-locked designers. */
  filter?: BoardFilter;
  /** Container for the filter pills above the table. */
  filterHost?: HTMLElement;
  /** Called when the visitor switches the leaderboard filter. */
  onFilterChange?: (filter: BoardFilter) => void;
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
  const {
    activeId = null,
    bestOwnDrag = null,
    filter = "all",
    filterHost,
    onFilterChange,
    expanded = true,
    foot,
    onToggleExpand,
  } = options;
  const ranked = yours ? [...entries, yours] : [...entries];
  ranked.sort((a, b) => a.drag - b.drag);

  // Designer rank (1..N) matches challenge.ts placeOf(): Bare cargo is the baseline ("–"), not a ranked designer.
  const rankMap = new Map<Entry, number>();
  let rankNum = 0;
  for (const entry of ranked) {
    if (entry !== bare) rankMap.set(entry, ++rankNum);
  }

  const { unlocked, total, next } = unlockSummary(entries, bare, bestOwnDrag);
  if (filterHost && onFilterChange) {
    const tabs: { id: BoardFilter; label: string }[] = [
      { id: "all", label: `All (${ranked.length})` },
      { id: "beaten", label: `Unlocked (${unlocked})` },
      { id: "locked", label: `Locked (${total - unlocked})` },
    ];
    filterHost.replaceChildren(...tabs.map(tab => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "board-filter";
      btn.textContent = tab.label;
      if (filter === tab.id) btn.setAttribute("aria-pressed", "true");
      btn.addEventListener("click", () => onFilterChange(tab.id));
      return btn;
    }));
  }

  const filtered = filter === "all"
    ? ranked
    : filter === "beaten"
      ? ranked.filter(entry => entry === yours || (entry !== bare && isUnlocked(entry, bare, yours, bestOwnDrag)))
      : ranked.filter(entry => entry !== bare && entry !== yours && !isUnlocked(entry, bare, yours, bestOwnDrag));

  const canCollapse = Boolean(filter === "all" && foot && onToggleExpand && filtered.length > COMPACT_TOP + 2);
  const visible = canCollapse && !expanded
    ? filtered.filter((entry, index) => (
      index < COMPACT_TOP || entry === bare || entry === yours || entry.id === activeId
    ))
    : filtered;

  const focusedShowId = document.activeElement instanceof HTMLButtonElement && body.contains(document.activeElement)
    ? document.activeElement.dataset.entryId ?? null
    : null;
  const focusedToggle = Boolean(
    foot && document.activeElement instanceof HTMLButtonElement && foot.contains(document.activeElement),
  );

  body.replaceChildren(...(visible.length > 0 ? visible.map(entry => {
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
    else if (entry !== bare && entry !== yours) row.classList.add("beaten");
    if (isActive) {
      row.classList.add("active");
      row.setAttribute("aria-current", "true");
    }
    const rank = rankMap.get(entry);
    // Half the spread: how far one position of the body on the grid lies from the mean at most.
    const official = entry.official
      ? entry.official.drag.toFixed(3) + " ±" + (entry.official.spread / 2).toFixed(3)
      : "";
    const best = entry.repeats ? entry.repeats.best.toFixed(3) + " of " + entry.repeats.attempts : "";
    row.append(
      cell(rank !== undefined ? String(rank) : "–", "rank"),
      nameCell(entry.name, entry === bare || (entry === yours && entry.name === "You")), cell(entry.drag.toFixed(3), "d"), cell(official, "d"), cell(best, "d"),
      cell(versusCargo, deltaClass), cell(show),
    );
    return row;
  }) : [emptyRow(filter === "beaten" ? "No designer shapes unlocked yet. Measure a fairing of your own to start unlocking them." : "All designer shapes are unlocked.")]));

  if (focusedShowId !== null) {
    const replacement = [...body.querySelectorAll<HTMLButtonElement>("button[data-entry-id]")]
      .find(button => button.dataset.entryId === focusedShowId);
    replacement?.focus({ preventScroll: true });
  }

  if (foot) {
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
        : `Show all ${filtered.length} rows (${filtered.length - visible.length} more)`;
      toggle.addEventListener("click", onToggleExpand);
      foot.replaceChildren(toggle, note);
      if (focusedToggle) toggle.focus({ preventScroll: true });
    } else {
      foot.replaceChildren(note);
    }
  }
}

function emptyRow(message: string): HTMLTableRowElement {
  const row = document.createElement("tr");
  const td = document.createElement("td");
  td.colSpan = 7;
  td.className = "small board-empty";
  td.textContent = message;
  row.append(td);
  return row;
}

/** A row's name. Only the page's own labels ("Bare cargo", the default "You") may be translated; a
 * designer's or a player's name is shown as written, whatever it says (see i18n.ts). */
function nameCell(name: string, pageLabel: boolean): HTMLTableCellElement {
  const td = cell(name);
  td.translate = pageLabel;
  return td;
}

function cell(content: string | HTMLElement, className?: string): HTMLTableCellElement {
  const td = document.createElement("td");
  if (className) td.className = className;
  td.append(content);
  return td;
}
