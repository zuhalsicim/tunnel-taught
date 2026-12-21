// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { Airfoil } from "../shapes.ts";
import type { Outline, Point } from "../tunnel/types.ts";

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

export interface GaugeView {
  valueText: string;
  fillPercent: string;
  aiPercent: string;
  markerHidden: boolean;
  aiTitle: string;
  statusText: string;
  better: boolean;
}

export const INK = "#141619";
export const PICKED = "#b4380b";
export const PAPER = "#faf8f5";
export const COLD = "#1f4e9c";
export const BETTER = "#1f6f54";
export const START_CORNERS = 16;
export const HANDLE_R = 5.5;
export const HANDLE_PICKED_R = 7.5;
export const PERCENT = 100;
export const REACH = { mouse: 12, pen: 16, touch: 24 } as const;
export const ARROWS: Record<string, Point> = {
  ArrowRight: [1, 0],
  ArrowLeft: [-1, 0],
  ArrowUp: [0, 1],
  ArrowDown: [0, -1],
};

export function cloneOutline(outline: Outline): Point[] {
  return outline.map(([x, y]): Point => [x, y]);
}

export function pointToSegmentDistance(
  px: number, py: number, ax: number, ay: number, bx: number, by: number,
): number {
  const dx = bx - ax, dy = by - ay;
  const len2 = dx * dx + dy * dy;
  const t = len2 === 0 ? 0 : Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

export function tryCapture(canvas: HTMLCanvasElement, pointerId: number): void {
  try {
    canvas.setPointerCapture(pointerId);
  } catch {
    // Synthetic or mobile WebView pointers without capture still move inside the canvas.
  }
}

export function nacaName({ thickness, camber, camberAt }: Airfoil): string {
  const m = Math.round(camber * PERCENT);
  const p = Math.round(camberAt * 10);
  return "NACA " + (m === 0 ? "00" : String(m) + p) + String(Math.round(thickness * PERCENT)).padStart(2, "0");
}

export function computeGaugeView(guessed: number | null, targets: DrafterTargets): GaugeView {
  const aiTitle = `${targets.bestAiName}: ${targets.bestAi.toFixed(3)}`;
  if (guessed === null) {
    return {
      valueText: "–",
      fillPercent: "0%",
      aiPercent: "0%",
      markerHidden: true,
      aiTitle,
      statusText: "Guesser unavailable; test directly in the wind tunnel.",
      better: false,
    };
  }
  const low = Math.min(targets.search, targets.bestAi) - 0.06;
  const high = targets.bare + 0.15;
  const pct = (v: number) => Math.max(0, Math.min(100, (1 - (v - low) / (high - low)) * 100));
  const gPct = pct(guessed).toFixed(1) + "%";
  const aiPct = pct(targets.bestAi).toFixed(1) + "%";
  const diffAi = guessed - targets.bestAi;
  const diffBare = 100 * (guessed / targets.bare - 1);
  if (diffAi <= 0) {
    return {
      valueText: guessed.toFixed(3),
      fillPercent: gPct,
      aiPercent: aiPct,
      markerHidden: false,
      aiTitle,
      statusText: `${Math.abs(diffAi).toFixed(3)} below ${targets.bestAiName} (${Math.abs(diffBare).toFixed(1)} % less drag than bare cargo).`,
      better: true,
    };
  }
  const barePart = diffBare <= 0 ? `${Math.abs(diffBare).toFixed(1)} % less` : `${diffBare.toFixed(1)} % more`;
  return {
    valueText: guessed.toFixed(3),
    fillPercent: gPct,
    aiPercent: aiPct,
    markerHidden: false,
    aiTitle,
    statusText: `${diffAi.toFixed(3)} above ${targets.bestAiName} (${barePart} than bare cargo).`,
    better: false,
  };
}
