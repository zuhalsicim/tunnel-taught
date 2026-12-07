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
): void {
  const ranked = yours ? [...entries, yours] : [...entries];
  ranked.sort((a, b) => a.drag - b.drag);

  body.replaceChildren(...ranked.map(entry => {
    // Whole per cent, so a shape within half a per cent of the cargo reads "0 %" and not "−0 %".
    const change = Math.round(100 * (entry.drag / bare.drag - 1));
    const sign = change > 0 ? "+" : change < 0 ? "−" : "";
    const versusCargo = entry === bare ? "" : sign + Math.abs(change) + " %";

    const show = document.createElement("button");
    show.textContent = "show";
    show.addEventListener("click", () => onShow(entry));

    const row = document.createElement("tr");
    if (entry === yours) row.className = "you";
    // Half the spread: how far one position of the body on the grid lies from the mean at most.
    const official = entry.official
      ? entry.official.drag.toFixed(3) + " ±" + (entry.official.spread / 2).toFixed(3)
      : "";
    const best = entry.repeats ? entry.repeats.best.toFixed(3) + " of " + entry.repeats.attempts : "";
    row.append(
      cell(entry.name), cell(entry.drag.toFixed(3), "d"), cell(official, "d"), cell(best, "d"),
      cell(versusCargo, "g"), cell(show),
    );
    return row;
  }));
}

function cell(content: string | HTMLElement, className?: string): HTMLTableCellElement {
  const td = document.createElement("td");
  if (className) td.className = className;
  td.append(content);
  return td;
}
