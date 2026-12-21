// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { createFlowProbe, guessOutline, loadGuesser, openBackend } from "./app/backend.ts";
import { createBoardState } from "./app/board-state.ts";
import { queryAppDom } from "./app/dom.ts";
import { renderHudReport, wireStageFileIo } from "./app/hud.ts";
import { wireShareAndOfficialDesk } from "./app/share-modal.ts";
import { createStageCamera } from "./app/stage-camera.ts";
import { buildExamLadders } from "./app/storage.ts";
import { readShapeLink } from "./challenge.ts";
import { attachDrafter } from "./drafter.ts";
import { attachPen } from "./draw.ts";
import type { Shape } from "./edit.ts";
import { startLanguage } from "./i18n.ts";
import { attachPanel } from "./panel.ts";
import { registerOfflineWorker, wireInstallButton } from "./pwa.ts";
import { TUNNEL } from "./tunnel/config.ts";
import type { Outline, Score } from "./tunnel/types.ts";
import { context2d, makeProjection, paintOverlay } from "./view.ts";

// German or English, before anything is written into the page (see i18n.ts).
startLanguage();

const dom = queryAppDom();
wireInstallButton(dom.installAppButton);
registerOfflineWorker();

const ctx = context2d(dom.viewCanvas);
const projection = makeProjection(dom.viewCanvas, TUNNEL);
const ladders = buildExamLadders();
const { entries, bare, practiceLadder, officialLadder, bestAi, bestPracticeAi, challenge } = ladders;
dom.toBeat.textContent = ladders.toBeatText;

const { tunnel, paintFlow, sample, computedOn } = await openBackend(dom.flowCanvas, dom.viewCanvas, ctx);
const school = await loadGuesser();
const guesser = school?.model ?? null;

let shape: Outline | null = null;
let label = "Bare cargo";
let guessed: number | null = null;
let booked = false;

const dismissHint = () => { dom.stageHint.hidden = true; };
dom.designDetails.addEventListener("toggle", () => { if (dom.designDetails.open) dismissHint(); });

const panel = attachPanel(dom.viewCanvas, projection, TUNNEL, tunnel, guesser, school?.weights ?? null, {
  commit: step => {
    dismissHint();
    boardState.setActiveEntryId(null);
    load(step.outline, step.name);
    boardState.awaitRow(step);
    boardState.showBoard();
  },
  restore: step => {
    dismissHint();
    boardState.selectActiveForOutline(step.outline);
    load(step.outline, step.name);
    boardState.awaitRow(step);
    boardState.showBoard();
  },
  onHistoryChange: ({ canUndo, canRedo }) => {
    dom.barUndoButton.disabled = !canUndo;
    dom.barRedoButton.disabled = !canRedo;
  },
});

const boardState = createBoardState(dom, entries, bare, {
  getShape: () => shape,
  dismissHint,
  loadFromElsewhere,
  onMeasured: (measuredShape, drag) => panel.measured(measuredShape, drag),
  onShowChallenge: entry => shareCtrl.showChallenge(entry),
});

let cancelActivePen = () => {};
const stageCam = createStageCamera(dom, {
  panel,
  cancelPen: () => cancelActivePen(),
  onPreset: preset => { boardState.setActiveEntryId(null); loadFromElsewhere(preset); boardState.showBoard(); },
});

const probe = createFlowProbe(dom, ctx, projection, sample, stageCam.isGestureActive);
const pen = attachPen(
  dom.viewCanvas,
  projection,
  TUNNEL,
  (outline, mirrored) => {
    dismissHint();
    boardState.setActiveEntryId(null);
    const stepLabel = mirrored ? "drew a mirrored outline" : "drew a new outline";
    loadFromElsewhere({ outline, name: "Your shape", label: stepLabel, own: true, entry: "You" });
    boardState.showBoard();
  },
  event => stageCam.blocksPen() || panel.grab(event),
  {
    getMode: stageCam.getToolMode,
    getZoom: stageCam.getZoom,
    onShortStroke: mode => stageCam.showStageHint(mode === "mirror"
      ? "Trace a longer curve from nose to tail along one side"
      : "Draw a fuller curve around the cargo (or tap Mirror to draw one side)"),
    onDrawingChange: drawing => {
      if (drawing && stageCam.getToolMode() === "mirror") {
        stageCam.showStageHint("Mirror preview: release when the green outline wraps the cargo");
      }
    },
  },
);
cancelActivePen = () => pen.cancel();

const stageIo = wireStageFileIo(dom, {
  currentShape: () => shape,
  currentLabel: () => label,
  currentGuess: () => guessed,
  tunnel,
  onClear: () => {
    boardState.setActiveEntryId(bare.id);
    loadFromElsewhere({ outline: null, name: "Bare cargo", label: "bare cargo", own: false, entry: null });
    boardState.showBoard();
  },
  onAgain: () => load(shape, label),
  onImportedShape: next => { dismissHint(); boardState.setActiveEntryId(null); loadFromElsewhere(next); boardState.showBoard(); },
});

const shareCtrl = wireShareAndOfficialDesk({
  dom, tunnel, bare, entries, practiceLadder, officialLadder,
  bestAiMedian: bestAi.median,
  challengeJudge: challenge.judge,
  searchPractice: challenge.search.practice,
  searchOfficial: challenge.search.official,
  getYours: boardState.getYours,
  getScoreDetails: boardState.getScoreDetails,
  getShape: () => shape,
  getBestOwnDrag: boardState.getBestOwnDrag,
  getPlayerName: boardState.getPlayerName,
  setPlayerNameState: boardState.setPlayerName,
  getField: () => probe.currentField(),
  paintFlow,
  repaintOverlayAfterSnapshot: () => {
    paintOverlay(ctx, projection, TUNNEL, pen.stroke());
    panel.paint(ctx);
    probe.paintProbe();
  },
  showBoard: boardState.showBoard,
});

const drafter = attachDrafter(
  TUNNEL, guesser, school?.weights ?? null,
  { bare: bare.drag, bestAi: bestPracticeAi.drag, bestAiName: bestPracticeAi.name, search: challenge.search.practice },
  {
    apply: (outline, stepLabel, designName) => {
      dismissHint();
      boardState.setActiveEntryId(null);
      const appliedName = designName && designName !== "Bare cargo" ? designName : "Your shape";
      loadFromElsewhere({ outline, name: appliedName, label: stepLabel, own: true, entry: "You" });
      boardState.showBoard();
      if (dom.stageBox.getBoundingClientRect().top < 0) dom.stageBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
    },
  },
);
dom.openDrafterButton.addEventListener("click", () => { dismissHint(); drafter.open(shape, panel.best(), label); });

function load(outline: Outline | null, name: string): void {
  stageIo.bumpImportToken();
  shape = outline;
  booked = false;
  label = name;
  tunnel.setShape(outline);
  dom.exportButton.disabled = outline === null;
  dom.copyButton.disabled = outline === null;
  dom.barSmoothButton.disabled = outline === null;
  dom.copyButton.textContent = "Copy outline";
  dom.fileSay.textContent = "";
  dom.shapeLabel.textContent = name;
  dom.shapeLabel.translate = true;
  dom.dragNumber.textContent = "–";
  dom.statusLine.textContent = "measuring";
  dom.dragSplit.hidden = true;
  dom.hudShareSay.textContent = "";
  guessed = guessOutline(guesser, outline);
  dom.guessLine.textContent = guessed === null ? "" : "The school's guess before the run: " + guessed.toFixed(3);
  shareCtrl.syncChallenge();
}

function loadFromElsewhere(next: Shape): void {
  load(next.outline, next.name);
  boardState.awaitRow(next);
  panel.record(next);
}

const onBook = (score: Score): void => { if (boardState.book(score)) booked = true; };

function frame(now: number): void {
  if (drafter.isOpen()) { requestAnimationFrame(frame); return; }
  const health = tunnel.health();
  if (health === "lost") {
    dom.statusLine.textContent = "The graphics device was reset. Reload the page.";
    return;
  }
  if (health === "ok") tunnel.advanceFrame();
  paintFlow(probe.currentField());
  const rect = dom.viewCanvas.getBoundingClientRect();
  const uiScale = rect.width > 0 ? dom.viewCanvas.width / rect.width : 1;
  paintOverlay(ctx, projection, TUNNEL, pen.stroke(), {
    uiScale,
    preview: pen.preview(),
    mirrorAxis: stageCam.getToolMode() === "mirror",
    best: panel.handlesVisible() ? null : panel.best(),
  });
  panel.paint(ctx);
  probe.paintProbe();
  probe.readProbe(now);
  renderHudReport({ dom, tunnel, bareDrag: bare.drag, previewing: panel.previewing(), booked, guessed, onBook });
  requestAnimationFrame(frame);
}

dom.note.textContent = ladders.examNote + computedOn;
boardState.showBoard();
boardState.syncUnlockStatus();
const initialYours = boardState.getYours();
if (initialYours) shareCtrl.showChallenge(initialYours);
const sharedShape = readShapeLink(location.hash, TUNNEL);
if (sharedShape) {
  dismissHint();
  boardState.setActiveEntryId(null);
  loadFromElsewhere({ outline: sharedShape, name: "Shared shape", label: "opened a shared shape", own: false, entry: "Shared shape" });
  boardState.showBoard();
} else {
  loadFromElsewhere({ outline: null, name: "Bare cargo", label: "bare cargo", own: false, entry: null });
}
requestAnimationFrame(frame);
