// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { Entry } from "../board.ts";
import { askDesk, DESK_PAGE, shapeLink, type Rung } from "../challenge.ts";
import {
  buildLeaderboardIssueUrl, buildShareData, buildSharePost, buildShareUrls, canvasToPngBlob,
  highlightBeatenNames, renderShareCard, SITE_URL, type ShareResultData,
} from "../share.ts";
import { TUNNEL } from "../tunnel/config.ts";
import type { Field } from "../tunnel/probe.ts";
import type { Outline, Point, Tunnel } from "../tunnel/types.ts";
import type { AppDom } from "./dom.ts";
import { NOT_AI, placeText, saveBestRecord, savePlayerName } from "./storage.ts";

export interface ScoreDetails {
  pressureDrag: number;
  frictionDrag: number;
  liftSwing: number;
}

export interface ShareControllerParams {
  dom: AppDom;
  tunnel: Tunnel;
  bare: Entry;
  entries: readonly Entry[];
  practiceLadder: readonly Rung[];
  officialLadder: readonly Rung[];
  bestAiMedian: number;
  challengeJudge: number;
  searchPractice: number;
  searchOfficial: number;
  getYours(): Entry | null;
  getScoreDetails(): ScoreDetails | null;
  getShape(): Outline | null;
  getBestOwnDrag(): number | null;
  getPlayerName(): string;
  setPlayerNameState(name: string): void;
  getField(): Field;
  paintFlow(field: Field): void;
  repaintOverlayAfterSnapshot(): void;
  showBoard(): void;
}

export function wireShareAndOfficialDesk(p: ShareControllerParams) {
  const { dom } = p;
  let askingFor: Entry | null = null;

  function pageBaseUrl(): string {
    return location.protocol.startsWith("http") ? location.href.split("#")[0] : SITE_URL;
  }

  function syncChallenge(): void {
    const yours = p.getYours();
    const shape = p.getShape();
    const onShow = yours !== null && shape === yours.points;
    const hasShareable = yours !== null && yours.points !== null;
    dom.officialButton.disabled = !onShow || askingFor === yours || yours?.official !== null;
    dom.shareButton.disabled = !hasShareable;
    dom.submitBoardButton.disabled = !hasShareable;
    dom.hudVerdict.hidden = !hasShareable;
  }

  function currentShareData(): ShareResultData | null {
    const yours = p.getYours();
    if (!yours?.points) return null;
    const details = p.getScoreDetails();
    return buildShareData({
      playerName: p.getPlayerName() || yours.name,
      outline: yours.points,
      practiceDrag: yours.drag,
      bare: p.bare,
      entries: p.entries,
      notAiIds: NOT_AI,
      pressureDrag: details?.pressureDrag ?? null,
      frictionDrag: details?.frictionDrag ?? null,
      liftSwing: details?.liftSwing ?? null,
      officialDrag: yours.official?.drag ?? null,
      officialSpread: yours.official?.spread ?? null,
    });
  }

  function syncHudVerdictLinks(): void {
    const data = currentShareData();
    if (!data) return;
    const pageBase = pageBaseUrl();
    const postText = buildSharePost(data, pageBase);
    const urls = buildShareUrls(data, postText, pageBase);
    dom.hudPostXLink.href = urls.x;
  }

  function applyPlayerName(raw: string, source: "hud" | "share"): void {
    const trimmed = raw.trim().slice(0, 32);
    p.setPlayerNameState(trimmed);
    savePlayerName(trimmed);
    if (source !== "hud" && dom.hudPlayerNameInput.value !== raw) dom.hudPlayerNameInput.value = raw;
    if (source !== "share" && dom.shareNameInput.value !== raw) dom.shareNameInput.value = raw;
    const yours = p.getYours();
    if (yours) {
      yours.name = trimmed || "You";
      p.showBoard();
    }
    syncHudVerdictLinks();
    if (dom.shareDialog.open) syncShareDialog(false);
  }

  dom.hudPlayerNameInput.value = p.getPlayerName();
  dom.hudPlayerNameInput.addEventListener("input", () => applyPlayerName(dom.hudPlayerNameInput.value, "hud"));
  dom.hudCopyLinkButton.addEventListener("click", () => {
    const yours = p.getYours();
    if (!yours?.points) return;
    navigator.clipboard.writeText(shapeLink(pageBaseUrl(), yours.points)).then(
      () => { dom.hudShareSay.textContent = "Copied direct playable shape link."; },
      () => { dom.hudShareSay.textContent = "Copy failed."; },
    );
  });
  dom.hudSubmitBoardButton.addEventListener("click", () => {
    const data = currentShareData();
    if (!data) return;
    window.open(buildLeaderboardIssueUrl(data, pageBaseUrl()), "_blank", "noopener");
  });

  function showChallenge(entry: Entry): void {
    const data = currentShareData();
    if (data) {
      const names = highlightBeatenNames(data.beatenLlms, 3);
      const sample = names.length > 0 ? ` (including ${names.join(", ")})` : "";
      const summary = data.beatenLlms.length === 0
        ? `Rank #${data.place} of ${data.of}. Keep sculpting to beat your first AI designer.`
        : `Rank #${data.place} of ${data.of} · Beat ${data.beatenLlms.length} of ${data.totalLlms} AI designers${sample}.`;
      dom.beatenSummaryLine.textContent = summary;
      dom.hudRankLine.textContent = summary;
      syncHudVerdictLinks();
    } else {
      dom.beatenSummaryLine.textContent = "";
      dom.hudRankLine.textContent = "";
    }
    dom.practiceLine.textContent = "Practice judge, the tunnel of this page: " + entry.drag.toFixed(3)
      + ". Among the designers' typical shapes in the same tunnel, " + placeText(entry.drag, p.practiceLadder)
      + ". The long search's winner reads " + p.searchPractice.toFixed(3) + " here.";
    dom.officialLine.textContent = "";
    dom.officialButton.textContent = "Get the official score";
    dom.shareButton.textContent = "Share score & card";
    syncChallenge();
  }

  dom.officialButton.addEventListener("click", async () => {
    const asked = p.getYours();
    if (!asked) return;
    askingFor = asked;
    syncChallenge();
    dom.officialButton.textContent = "Asking the desk";
    dom.officialLine.textContent = "Asking the official desk on Hugging Face. A desk that has slept takes about a minute "
      + "to wake.";
    const answer = await askDesk(asked.points);
    if (askingFor === asked) askingFor = null;
    if (p.getYours() !== asked) {
      syncChallenge();
      return;
    }
    dom.officialButton.textContent = "Ask again";
    syncChallenge();
    if (p.getShape() !== asked.points) {
      dom.officialLine.textContent = "The desk's answer came while another shape was on show, so it was set aside. "
        + "Show your shape again with its row on the board to ask once more.";
      return;
    }
    if (!answer.ok) {
      const reason = /ZeroGPU/.test(answer.error)
        ? "Hugging Face has no free card time left today for calls from this page at your address"
        : answer.error;
      const desk = document.createElement("a");
      desk.href = DESK_PAGE;
      desk.textContent = "the official desk";
      dom.officialLine.replaceChildren(
        "No official score: " + reason + ". Copy the outline and paste it at ",
        desk,
        " yourself; signed in to Hugging Face you get more card time there.",
      );
      return;
    }
    if (answer.judge !== p.challengeJudge) {
      dom.officialLine.textContent = "The desk answered with judge " + answer.judge + " and the board was scored by "
        + "judge " + p.challengeJudge + ", so the two are not compared.";
      return;
    }
    dom.officialButton.textContent = "Official score in";
    asked.official = { drag: answer.drag, spread: answer.spread };
    const bestOwnDrag = p.getBestOwnDrag();
    const details = p.getScoreDetails();
    if (asked.points && bestOwnDrag !== null && Math.abs(asked.drag - bestOwnDrag) < 1e-6) {
      saveBestRecord({
        outline: asked.points.map(([x, y]): Point => [x, y]),
        drag: asked.drag,
        pressureDrag: details?.pressureDrag,
        frictionDrag: details?.frictionDrag,
        liftSwing: details?.liftSwing,
        official: asked.official,
      });
    }
    syncChallenge();
    p.showBoard();
    const verdict = answer.drag < p.searchOfficial
      ? " That is below every AI designer's median and below the long search."
      : answer.drag < p.bestAiMedian ? " That is below every AI designer's median." : "";
    dom.officialLine.textContent = "Official judge, the desk on Hugging Face: " + answer.drag.toFixed(3) + " ±"
      + (answer.spread / 2).toFixed(3) + ". Among the designers' median official drags on the exam board, "
      + placeText(answer.drag, p.officialLadder) + "." + verdict
      + " One shape of yours against the middle attempt of each designer.";
  });

  function renderCurrentShareCard(): ShareResultData | null {
    const data = currentShareData();
    if (!data) return null;
    const yours = p.getYours();
    const onShow = yours !== null && p.getShape() === yours.points && p.tunnel.health() === "ok";
    let snapshot: HTMLCanvasElement | null = null;
    if (onShow) {
      p.paintFlow(p.getField());
      snapshot = dom.flowCanvas.hidden ? dom.viewCanvas : dom.flowCanvas;
    }
    renderShareCard(dom.shareCardCanvas, data, TUNNEL, snapshot);
    if (onShow && dom.flowCanvas.hidden) {
      p.repaintOverlayAfterSnapshot();
    }
    return data;
  }

  function triggerCardDownload(data: ShareResultData, blob: Blob): void {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `tunnel-taught-rank-${data.place}-drag-${data.practiceDrag.toFixed(3)}.png`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function syncShareDialog(resetText: boolean): ShareResultData | null {
    const data = renderCurrentShareCard();
    if (!data) return null;
    const pageBase = pageBaseUrl();
    if (resetText) dom.shareTextArea.value = buildSharePost(data, pageBase);
    const urls = buildShareUrls(data, dom.shareTextArea.value, pageBase);
    dom.shareLinks.x.href = urls.x;
    dom.shareLinks.bluesky.href = urls.bluesky;
    dom.shareLinks.linkedin.href = urls.linkedin;
    dom.shareLinks.threads.href = urls.threads;
    dom.shareLinks.reddit.href = urls.reddit;
    dom.shareLinks.hackernews.href = urls.hackernews;
    dom.shareLinks.whatsapp.href = urls.whatsapp;
    dom.shareLinks.telegram.href = urls.telegram;
    dom.shareLinks.email.href = urls.email;
    dom.shareLinks.leaderboardIssue.href = urls.leaderboardIssue;
    return data;
  }

  function openShareModal(): void {
    dom.shareNameInput.value = p.getPlayerName();
    dom.shareSay.textContent = "";
    dom.shareNativeButton.hidden = typeof navigator.share !== "function";
    dom.shareDownloadButton.classList.toggle("primary", dom.shareNativeButton.hidden);
    if (!syncShareDialog(true)) return;
    dom.shareDialog.showModal();
    (dom.shareNativeButton.hidden ? dom.shareDownloadButton : dom.shareNativeButton).focus({ preventScroll: true });
  }

  dom.shareButton.addEventListener("click", openShareModal);
  dom.hudShareButton.addEventListener("click", openShareModal);
  dom.hudDownloadCardButton.addEventListener("click", async () => {
    const data = renderCurrentShareCard();
    if (!data) return;
    const blob = await canvasToPngBlob(dom.shareCardCanvas);
    if (!blob) {
      dom.hudShareSay.textContent = "Could not render PNG image.";
      return;
    }
    triggerCardDownload(data, blob);
    dom.hudShareSay.textContent = "Downloaded 1200×630 PNG score card.";
  });
  dom.hudCopyCardButton.addEventListener("click", async () => {
    const data = renderCurrentShareCard();
    if (!data) return;
    const blob = await canvasToPngBlob(dom.shareCardCanvas);
    if (!blob) {
      dom.hudShareSay.textContent = "Could not render PNG image.";
      return;
    }
    if (typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
      try {
        await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
        dom.hudShareSay.textContent = "Copied score card image to clipboard. Paste it into any app.";
        return;
      } catch {
        // Fall back to direct PNG download below when clipboard image permission is unavailable.
      }
    }
    triggerCardDownload(data, blob);
    dom.hudShareSay.textContent = "Downloaded 1200×630 PNG score card.";
  });
  dom.submitBoardButton.addEventListener("click", () => {
    const data = currentShareData();
    if (!data) return;
    window.open(buildLeaderboardIssueUrl(data, pageBaseUrl()), "_blank", "noopener");
  });
  dom.shareCloseButton.addEventListener("click", () => dom.shareDialog.close());
  dom.shareDialog.addEventListener("click", event => {
    if (event.target === dom.shareDialog) dom.shareDialog.close();
  });
  dom.shareNameInput.addEventListener("input", () => applyPlayerName(dom.shareNameInput.value, "share"));
  dom.shareTextArea.addEventListener("input", () => syncShareDialog(false));

  dom.shareDownloadButton.addEventListener("click", async () => {
    const data = currentShareData();
    if (!data) return;
    const blob = await canvasToPngBlob(dom.shareCardCanvas);
    if (!blob) {
      dom.shareSay.textContent = "Could not render PNG image.";
      return;
    }
    triggerCardDownload(data, blob);
    dom.shareSay.textContent = "Downloaded 1200×630 PNG score card.";
  });

  dom.shareCopyImageButton.addEventListener("click", async () => {
    const blob = await canvasToPngBlob(dom.shareCardCanvas);
    if (!blob || typeof ClipboardItem === "undefined" || !navigator.clipboard?.write) {
      dom.shareSay.textContent = "Image clipboard copy is not supported in this browser. Use Download PNG instead.";
      return;
    }
    try {
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      dom.shareSay.textContent = "Copied score card image to clipboard. Paste it into any app.";
    } catch {
      dom.shareSay.textContent = "Could not copy image to clipboard. Use Download PNG instead.";
    }
  });

  dom.shareCopyTextButton.addEventListener("click", () => {
    navigator.clipboard.writeText(dom.shareTextArea.value).then(
      () => { dom.shareSay.textContent = "Copied post text to clipboard."; },
      () => { dom.shareSay.textContent = "Copy failed."; },
    );
  });

  dom.shareCopyLinkButton.addEventListener("click", () => {
    const yours = p.getYours();
    if (!yours?.points) return;
    navigator.clipboard.writeText(shapeLink(pageBaseUrl(), yours.points)).then(
      () => { dom.shareSay.textContent = "Copied direct playable shape link."; },
      () => { dom.shareSay.textContent = "Copy failed."; },
    );
  });

  dom.shareNativeButton.addEventListener("click", async () => {
    const data = currentShareData();
    if (!data || typeof navigator.share !== "function") return;
    const blob = await canvasToPngBlob(dom.shareCardCanvas);
    const payload: ShareData = {
      title: `Tunnel-Taught: Rank #${data.place} (drag ${data.practiceDrag.toFixed(3)})`,
      text: dom.shareTextArea.value,
      url: pageBaseUrl(),
    };
    if (blob) {
      const file = new File([blob], `tunnel-taught-score-${data.practiceDrag.toFixed(3)}.png`, { type: "image/png" });
      if (typeof navigator.canShare === "function" && navigator.canShare({ files: [file] })) {
        payload.files = [file];
      }
    }
    try {
      await navigator.share(payload);
      dom.shareSay.textContent = "Shared.";
    } catch {
      // User dismissed the OS share sheet.
    }
  });

  return { showChallenge, syncChallenge };
}
