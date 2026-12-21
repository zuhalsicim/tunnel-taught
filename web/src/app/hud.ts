// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { unlockSummary, type Entry } from "../board.ts";
import type { Shape } from "../edit.ts";
import { downloadTextFile, exportFileName, readDesignFile, serializeDesignJson, type ParseDesignResult } from "../io.ts";
import { TUNNEL } from "../tunnel/config.ts";
import type { Outline, Score, Tunnel } from "../tunnel/types.ts";
import type { AppDom } from "./dom.ts";

/** Before the measurement window opens: the mean drag of the last 1200 steps, once twice as many have run. */
export function roughDrag(tunnel: Tunnel): number | null {
  const per = tunnel.stepsPerSample;
  const have = Math.floor(tunnel.time() / per), span = Math.ceil(1200 / per);
  if (have <= 2 * span) return null;
  let sum = 0;
  for (let i = have - span; i < have; i++) sum += tunnel.dragSamples[i];
  return sum / span;
}

export function formatUnlockStatus(
  entries: readonly Entry[],
  bare: Entry,
  bestOwnDrag: number | null,
  newlyUnlocked: readonly Entry[] = [],
): string {
  const { unlocked, total, next } = unlockSummary(entries, bare, bestOwnDrag);
  if (newlyUnlocked.length > 0) {
    const hardest = newlyUnlocked.reduce((best, item) => item.drag < best.drag ? item : best);
    const tail = next
      ? ` Next to unlock: ${next.name} (${next.drag.toFixed(3)}).`
      : " All designer shapes are now unlocked.";
    return `Unlocked ${newlyUnlocked.length} ${newlyUnlocked.length === 1 ? "shape" : "shapes"} (down to ${hardest.name}). ${unlocked} of ${total} unlocked.${tail}`;
  }
  if (unlocked === 0) {
    return `0 of ${total} designer shapes unlocked. Measure a shape of your own to start unlocking the leaderboard.`;
  }
  if (next) {
    return `${unlocked} of ${total} designer shapes unlocked (your best: ${bestOwnDrag!.toFixed(3)}). Beat ${next.drag.toFixed(3)} to unlock ${next.name}.`;
  }
  return `All ${total} designer shapes unlocked (your best: ${bestOwnDrag!.toFixed(3)}).`;
}

export interface ReportParams {
  dom: AppDom;
  tunnel: Tunnel;
  bareDrag: number;
  previewing: boolean;
  booked: boolean;
  guessed: number | null;
  onBook(score: Score): void;
}

export function renderHudReport(params: ReportParams): void {
  const { dom, tunnel, bareDrag, previewing, booked, guessed, onBook } = params;
  const score = tunnel.score();
  dom.progressBar.style.width = (100 * Math.min(1, tunnel.time() / tunnel.steps)).toFixed(1) + "%";
  if (score?.done && !booked && tunnel.health() !== "unstable") onBook(score);
  if (previewing) {
    dom.dragNumber.textContent = "–";
    dom.dragSplit.hidden = true;
    dom.statusLine.textContent = "let go of the point to measure this shape";
    return;
  }
  if (tunnel.health() === "unstable" || (score !== null && !Number.isFinite(score.drag))) {
    dom.dragSplit.hidden = true;
    dom.statusLine.textContent = "The flow became unstable for this shape. That happens to tall ones; try a lower one.";
    return;
  }
  if (!score) {
    dom.dragSplit.hidden = true;
    const rough = roughDrag(tunnel);
    if (rough !== null) dom.dragNumber.textContent = "~" + rough.toFixed(2);
    dom.statusLine.textContent = "letting the flow settle, the number is rough";
    return;
  }
  dom.dragNumber.textContent = score.drag.toFixed(3);
  const pShare = score.drag > 0 ? Math.max(0, Math.min(100, (score.pressureDrag / score.drag) * 100)) : 50;
  const fShare = 100 - pShare;
  dom.splitPressureBar.style.width = pShare.toFixed(1) + "%";
  dom.splitFrictionBar.style.width = fShare.toFixed(1) + "%";
  const wake = score.liftSwing > 0.01 ? " · Shedding ±" + score.liftSwing.toFixed(2) : " · Steady wake";
  dom.splitText.textContent = "Pressure " + score.pressureDrag.toFixed(2) + " (" + Math.round(pShare) + " %) · Friction "
    + score.frictionDrag.toFixed(2) + " (" + Math.round(fShare) + " %)" + wake;
  dom.dragSplit.hidden = false;
  const change = 100 * (score.drag / bareDrag - 1);
  const versusCargo = Math.abs(change) < 0.05
    ? "same as the bare cargo"
    : Math.abs(change).toFixed(1) + " % " + (change < 0 ? "less" : "more") + " drag than the bare cargo";
  if (!score.done) {
    dom.statusLine.textContent = "measuring, " + versusCargo + " so far";
    return;
  }
  dom.statusLine.textContent = versusCargo + ".";
  if (guessed !== null) {
    const off = 100 * (guessed / score.drag - 1);
    dom.guessLine.textContent = "The school's guess before the run was " + guessed.toFixed(3) + ", "
      + Math.abs(off).toFixed(1) + " % " + (off < 0 ? "low" : "high") + ".";
  }
}

export interface StageFileIoCallbacks {
  currentShape(): Outline | null;
  currentLabel(): string;
  currentGuess(): number | null;
  tunnel: Tunnel;
  onClear(): void;
  onAgain(): void;
  onImportedShape(shape: Shape): void;
}

export function wireStageFileIo(dom: AppDom, cb: StageFileIoCallbacks) {
  let importToken = 0;

  dom.clearButton.addEventListener("click", () => cb.onClear());
  dom.againButton.addEventListener("click", () => cb.onAgain());
  dom.copyButton.addEventListener("click", () => {
    const copied = cb.currentShape();
    if (!copied) return;
    const say = (text: string) => { if (cb.currentShape() === copied) dom.copyButton.textContent = text; };
    navigator.clipboard.writeText(JSON.stringify(copied)).then(() => say("Copied"), () => say("Copy failed"));
  });

  function applyImportedDesign(result: ParseDesignResult): void {
    if (!result.ok) {
      dom.fileSay.textContent = result.error;
      return;
    }
    const importedName = result.design.name ?? "Your shape";
    cb.onImportedShape({
      outline: result.design.points,
      name: importedName,
      label: "imported " + importedName,
      own: true,
      entry: "You",
    });
    dom.fileSay.textContent = `Imported ${importedName} (${result.design.points.length} points).`;
  }

  async function importMainFile(file: File): Promise<void> {
    const token = ++importToken;
    const result = await readDesignFile(file, TUNNEL);
    if (token !== importToken) return;
    applyImportedDesign(result);
  }

  dom.importButton.addEventListener("click", () => dom.importFileInput.click());
  dom.importFileInput.addEventListener("change", () => {
    const file = dom.importFileInput.files?.[0];
    dom.importFileInput.value = "";
    if (!file) return;
    void importMainFile(file);
  });

  dom.exportButton.addEventListener("click", () => {
    const shape = cb.currentShape();
    if (!shape) return;
    const label = cb.currentLabel();
    const score = cb.tunnel.score();
    const filename = exportFileName(label, "json");
    const content = serializeDesignJson(shape, {
      name: label,
      practiceDrag: score?.done ? score.drag : null,
      schoolGuess: cb.currentGuess(),
    });
    downloadTextFile(filename, content, "application/json;charset=utf-8");
    dom.fileSay.textContent = `Exported ${filename}.`;
  });

  dom.stageBox.addEventListener("dragover", event => {
    if (!event.dataTransfer?.types.includes("Files")) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    dom.stageBox.classList.add("drop-active");
  });
  dom.stageBox.addEventListener("dragleave", event => {
    if (!dom.stageBox.contains(event.relatedTarget as Node | null)) {
      dom.stageBox.classList.remove("drop-active");
    }
  });
  dom.stageBox.addEventListener("drop", event => {
    event.preventDefault();
    dom.stageBox.classList.remove("drop-active");
    const file = event.dataTransfer?.files?.[0];
    if (!file) return;
    void importMainFile(file);
  });

  return {
    bumpImportToken: () => { importToken++; },
  };
}
