// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { isUnlocked, renderBoard, unlockSummary, type BoardFilter, type Entry } from "../board.ts";
import type { Shape } from "../edit.ts";
import type { Outline, Point, Score } from "../tunnel/types.ts";
import type { AppDom } from "./dom.ts";
import { formatUnlockStatus } from "./hud.ts";
import type { ScoreDetails } from "./share-modal.ts";
import {
  ATTEMPTS_KEY, LAST_OWN_DRAG_KEY, readBestOwnDrag, readNumberKey, readPlayerName, readSavedRecord,
  saveBestOwnDrag, saveBestRecord, saveNumberKey,
} from "./storage.ts";

export interface BoardStateCallbacks {
  getShape(): Outline | null;
  dismissHint(): void;
  loadFromElsewhere(next: Shape): void;
  onMeasured(shape: Outline | null, drag: number): void;
  onShowChallenge(entry: Entry): void;
}

export function createBoardState(
  dom: AppDom,
  entries: readonly Entry[],
  bare: Entry,
  cb: BoardStateCallbacks,
) {
  let yours: Entry | null = null;
  let activeEntryId: string | null = bare.id;
  let boardExpanded = false;
  let boardFilter: BoardFilter = "all";
  let awaitingResult = false;
  let awaitingOwn = false;
  let yoursName = "You";
  let yoursScoreDetails: ScoreDetails | null = null;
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

  function awaitRow(next: Shape): void {
    awaitingResult = next.entry !== null && yours?.points !== next.outline;
    awaitingOwn = next.own;
    yoursName = next.entry ?? "You";
  }

  function syncPlayerProgress(): void {
    const { unlocked, total, next } = unlockSummary(entries, bare, bestOwnDrag);
    if (attemptCount === 0 && bestOwnDrag === null) {
      dom.attemptLine.textContent = "";
    } else {
      const parts: string[] = [];
      if (attemptCount > 0) parts.push(`Attempt #${attemptCount}`);
      if (bestOwnDrag !== null) parts.push(`Personal best ${bestOwnDrag.toFixed(3)}`);
      if (lastDeltaMessage) parts.push(lastDeltaMessage);
      dom.attemptLine.textContent = parts.join(" · ");
    }
    if (next) {
      const span = Math.max(0.05, bare.drag - next.drag);
      const doneRatio = bestOwnDrag === null ? 0 : Math.max(0, Math.min(1, (bare.drag - bestOwnDrag) / span));
      dom.nextTargetFill.style.width = `${Math.round(doneRatio * 100)}%`;
      dom.nextTargetBar.hidden = false;
      dom.nextTargetLine.textContent = bestOwnDrag === null
        ? `Measure one fairing to unlock models (first: ${next.name}, ${next.drag.toFixed(3)})`
        : `Next to beat: ${next.name} (${next.drag.toFixed(3)}) · ${(bestOwnDrag - next.drag).toFixed(3)} to go`;
    } else {
      dom.nextTargetFill.style.width = "100%";
      dom.nextTargetBar.hidden = false;
      dom.nextTargetLine.textContent = `${unlocked} of ${total} designer shapes beaten`;
    }
  }

  function syncUnlockStatus(newlyUnlocked: readonly Entry[] = []): void {
    syncPlayerProgress();
    dom.unlockStatusLine.textContent = formatUnlockStatus(entries, bare, bestOwnDrag, newlyUnlocked);
  }

  function selectActiveForOutline(outline: Outline | null): void {
    if (outline === null) activeEntryId = bare.id;
    else if (yours && outline === yours.points) activeEntryId = yours.id;
    else activeEntryId = entries.find(entry => entry.points === outline)?.id ?? null;
  }

  function showBoard(): void {
    renderBoard(dom.boardBody, entries, yours, bare, entry => {
      if (!isUnlocked(entry, bare, yours, bestOwnDrag)) return;
      cb.dismissHint();
      activeEntryId = entry.id;
      const mine = entry === yours;
      cb.loadFromElsewhere({
        outline: entry.points,
        name: mine && entry.name === "You" ? "Your shape" : entry.name,
        label: "showed " + (mine ? "your shape" : entry.name),
        own: mine && entry.name === "You",
        entry: mine ? entry.name : null,
      });
      dom.shapeLabel.translate = mine ? entry.name === "You" : entry === bare;
      showBoard();
      if (dom.stageBox.getBoundingClientRect().top < 0) {
        dom.stageBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    }, {
      activeId: activeEntryId,
      bestOwnDrag,
      filter: boardFilter,
      filterHost: dom.boardFilters,
      onFilterChange: nextFilter => { boardFilter = nextFilter; showBoard(); },
      expanded: boardExpanded,
      foot: dom.boardFoot,
      onToggleExpand: () => { boardExpanded = !boardExpanded; showBoard(); },
    });
  }

  function book(score: Score): boolean {
    if (!Number.isFinite(score.drag)) return false;
    const shape = cb.getShape();
    const drag = score.drag;
    cb.onMeasured(shape, drag);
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
        newlyUnlocked = entries.filter(
          entry => entry !== bare && (prevBest === null || prevBest > entry.drag) && drag <= entry.drag,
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
      cb.onShowChallenge(yours);
    } else if (newlyUnlocked.length > 0) {
      showBoard();
      syncUnlockStatus(newlyUnlocked);
    } else {
      syncPlayerProgress();
    }
    return true;
  }

  return {
    getYours: () => yours,
    getScoreDetails: () => yoursScoreDetails,
    getBestOwnDrag: () => bestOwnDrag,
    getPlayerName: () => playerName,
    setPlayerName: (next: string) => { playerName = next; },
    setActiveEntryId: (id: string | null) => { activeEntryId = id; },
    selectActiveForOutline,
    awaitRow,
    syncUnlockStatus,
    showBoard,
    book,
  };
}
