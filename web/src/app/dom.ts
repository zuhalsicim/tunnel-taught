// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { ToolMode } from "../draw.ts";
import type { Field } from "../tunnel/probe.ts";

function byId<T extends HTMLElement>(id: string, kind: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof kind)) throw new Error(`index.html has no #${id} of the expected kind.`);
  return element;
}

export function queryAppDom() {
  const stageBox = byId("stage", HTMLElement);
  const stageViewport = byId("stage-viewport", HTMLElement);
  const stagePlane = byId("stage-plane", HTMLElement);
  const stageHint = byId("stage-hint", HTMLElement);
  const modeButtons: Record<ToolMode, HTMLButtonElement> = {
    draw: byId("mode-draw", HTMLButtonElement),
    mirror: byId("mode-mirror", HTMLButtonElement),
    move: byId("mode-move", HTMLButtonElement),
    pan: byId("mode-pan", HTMLButtonElement),
  };
  const zoomOutButton = byId("zoom-out", HTMLButtonElement);
  const zoomFocusButton = byId("zoom-focus", HTMLButtonElement);
  const zoomFitButton = byId("zoom-fit", HTMLButtonElement);
  const zoomInButton = byId("zoom-in", HTMLButtonElement);
  const zoomLabel = byId("zoom-label", HTMLElement);
  const barUndoButton = byId("bar-undo", HTMLButtonElement);
  const barRedoButton = byId("bar-redo", HTMLButtonElement);
  const barSmoothButton = byId("bar-smooth", HTMLButtonElement);
  const moreToggleButton = byId("more-toggle", HTMLButtonElement);
  const stageBarExtra = byId("stage-bar-extra", HTMLElement);
  const moreToolsDetails = byId("more-tools", HTMLDetailsElement);
  const hudPlayerNameInput = byId("hud-player-name", HTMLInputElement);
  const hudPostXLink = byId("hud-post-x", HTMLAnchorElement);
  const hudCopyLinkButton = byId("hud-copy-link", HTMLButtonElement);
  const hudSubmitBoardButton = byId("hud-submit-board", HTMLButtonElement);
  const startWallButton = byId("start-wall", HTMLButtonElement);
  const startReverseButton = byId("start-reverse", HTMLButtonElement);
  const startRandomButton = byId("start-random", HTMLButtonElement);
  const attemptLine = byId("attempt-line", HTMLElement);
  const nextTargetBar = byId("next-target-bar", HTMLElement);
  const nextTargetFill = byId("next-target-fill", HTMLElement);
  const nextTargetLine = byId("next-target-line", HTMLElement);
  const engageFocusButton = byId("engage-focus", HTMLButtonElement);
  const copyLlmPromptButton = byId("copy-llm-prompt", HTMLButtonElement);
  const llmPromptSay = byId("llm-prompt-say", HTMLElement);
  const designDetails = byId("design", HTMLDetailsElement);
  const openDrafterButton = byId("open-drafter", HTMLButtonElement);
  const installAppButton = byId("install-app", HTMLButtonElement);
  const viewCanvas = byId("view", HTMLCanvasElement);
  const flowCanvas = byId("flow", HTMLCanvasElement);
  const progressBar = byId("prog", HTMLElement);
  const shapeLabel = byId("who", HTMLElement);
  const dragNumber = byId("drag", HTMLElement);
  const statusLine = byId("status", HTMLElement);
  const dragSplit = byId("drag-split", HTMLElement);
  const splitPressureBar = byId("split-pressure-bar", HTMLElement);
  const splitFrictionBar = byId("split-friction-bar", HTMLElement);
  const splitText = byId("split-text", HTMLElement);
  const hudVerdict = byId("hud-verdict", HTMLElement);
  const hudRankLine = byId("hud-rank", HTMLElement);
  const hudShareButton = byId("hud-share", HTMLButtonElement);
  const hudCopyCardButton = byId("hud-copy-card", HTMLButtonElement);
  const hudDownloadCardButton = byId("hud-download-card", HTMLButtonElement);
  const hudShareSay = byId("hud-share-say", HTMLElement);
  const unlockStatusLine = byId("unlock-status", HTMLElement);
  const beatenSummaryLine = byId("beaten-summary", HTMLElement);
  const importButton = byId("import-design", HTMLButtonElement);
  const exportButton = byId("export-design", HTMLButtonElement);
  const importFileInput = byId("import-file", HTMLInputElement);
  const fileSay = byId("file-say", HTMLElement);
  const copyButton = byId("copy", HTMLButtonElement);
  const clearButton = byId("clear", HTMLButtonElement);
  const againButton = byId("again", HTMLButtonElement);
  const boardFilters = byId("board-filters", HTMLElement);
  const boardBody = byId("board", HTMLElement);
  const boardFoot = byId("board-foot", HTMLElement);
  const guessLine = byId("guess", HTMLElement);
  const practiceLine = byId("rank-practice", HTMLElement);
  const officialLine = byId("rank-official", HTMLElement);
  const officialButton = byId("official", HTMLButtonElement);
  const shareButton = byId("share", HTMLButtonElement);
  const submitBoardButton = byId("submit-board", HTMLButtonElement);
  const shareDialog = byId("share-dialog", HTMLDialogElement);
  const shareCloseButton = byId("share-close", HTMLButtonElement);
  const shareCardCanvas = byId("share-card", HTMLCanvasElement);
  const shareNameInput = byId("share-name", HTMLInputElement);
  const shareNativeButton = byId("share-native", HTMLButtonElement);
  const shareDownloadButton = byId("share-download", HTMLButtonElement);
  const shareCopyImageButton = byId("share-copy-image", HTMLButtonElement);
  const shareCopyTextButton = byId("share-copy-text", HTMLButtonElement);
  const shareCopyLinkButton = byId("share-copy-link", HTMLButtonElement);
  const shareSay = byId("share-say", HTMLElement);
  const shareTextArea = byId("share-text", HTMLTextAreaElement);
  const shareLinks = {
    x: byId("share-x", HTMLAnchorElement),
    bluesky: byId("share-bluesky", HTMLAnchorElement),
    linkedin: byId("share-linkedin", HTMLAnchorElement),
    threads: byId("share-threads", HTMLAnchorElement),
    reddit: byId("share-reddit", HTMLAnchorElement),
    hackernews: byId("share-hn", HTMLAnchorElement),
    whatsapp: byId("share-whatsapp", HTMLAnchorElement),
    telegram: byId("share-telegram", HTMLAnchorElement),
    email: byId("share-email", HTMLAnchorElement),
    leaderboardIssue: byId("share-submit-board", HTMLAnchorElement),
  };
  const fieldKey = byId("field-key", HTMLElement);
  const probeLine = byId("probe", HTMLElement);
  const fieldInputs: Record<Field, HTMLInputElement> = {
    swirl: byId("field-swirl", HTMLInputElement),
    speed: byId("field-speed", HTMLInputElement),
    pressure: byId("field-pressure", HTMLInputElement),
  };
  const toBeat = byId("to-beat", HTMLElement);
  const note = byId("note", HTMLElement);

  return {
    stageBox,
    stageViewport,
    stagePlane,
    stageHint,
    modeButtons,
    zoomOutButton,
    zoomFocusButton,
    zoomFitButton,
    zoomInButton,
    zoomLabel,
    barUndoButton,
    barRedoButton,
    barSmoothButton,
    moreToggleButton,
    stageBarExtra,
    moreToolsDetails,
    hudPlayerNameInput,
    hudPostXLink,
    hudCopyLinkButton,
    hudSubmitBoardButton,
    startWallButton,
    startReverseButton,
    startRandomButton,
    attemptLine,
    nextTargetBar,
    nextTargetFill,
    nextTargetLine,
    engageFocusButton,
    copyLlmPromptButton,
    llmPromptSay,
    designDetails,
    openDrafterButton,
    installAppButton,
    viewCanvas,
    flowCanvas,
    progressBar,
    shapeLabel,
    dragNumber,
    statusLine,
    dragSplit,
    splitPressureBar,
    splitFrictionBar,
    splitText,
    hudVerdict,
    hudRankLine,
    hudShareButton,
    hudCopyCardButton,
    hudDownloadCardButton,
    hudShareSay,
    unlockStatusLine,
    beatenSummaryLine,
    importButton,
    exportButton,
    importFileInput,
    fileSay,
    copyButton,
    clearButton,
    againButton,
    boardFilters,
    boardBody,
    boardFoot,
    guessLine,
    practiceLine,
    officialLine,
    officialButton,
    shareButton,
    submitBoardButton,
    shareDialog,
    shareCloseButton,
    shareCardCanvas,
    shareNameInput,
    shareNativeButton,
    shareDownloadButton,
    shareCopyImageButton,
    shareCopyTextButton,
    shareCopyLinkButton,
    shareSay,
    shareTextArea,
    shareLinks,
    fieldKey,
    probeLine,
    fieldInputs,
    toBeat,
    note,
  };
}

export type AppDom = ReturnType<typeof queryAppDom>;
