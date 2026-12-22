// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Score summary, social share links across every major platform/app, GitHub open-leaderboard submission,
// and a crisp 1200x630 PNG result card rendered on a 2D canvas right in the browser.
import type { Entry } from "./board.ts";
import { placeOf, shapeLink } from "./challenge.ts";
import { CARGO_RADIUS } from "./edit.ts";
import type { Outline, TunnelConfig } from "./tunnel/types.ts";

export const SITE_URL = "https://zuhalsicimkaradavut.com/tunnel-taught/";
export const REPO_ISSUES_URL = "https://github.com/zuhalsicim/tunnel-taught/issues/new";

export interface ShareResultData {
  playerName: string;
  outline: Outline;
  practiceDrag: number;
  bareDrag: number;
  pressureDrag?: number | null;
  frictionDrag?: number | null;
  liftSwing?: number | null;
  officialDrag?: number | null;
  officialSpread?: number | null;
  place: number;
  of: number;
  beatenLlms: readonly Entry[];
  totalLlms: number;
  bestAiName: string;
  bestAiDrag: number;
}

export interface ShareUrls {
  x: string;
  bluesky: string;
  linkedin: string;
  threads: string;
  reddit: string;
  hackernews: string;
  whatsapp: string;
  telegram: string;
  email: string;
  leaderboardIssue: string;
}

/** Shortens a leaderboard model name for crisp social posts and score cards. */
export function shortModelName(name: string): string {
  return name
    .replace(/\s*\(Kaggle\)\s*/gi, "")
    .replace(/,\s*taught here:.*$/i, " (tuned)")
    .replace(/\s+/g, " ")
    .trim();
}

/** Computes leaderboard rank and the exact list of AI/LLM designers beaten by `drag` (strongest first). */
export function buildShareData(params: {
  playerName: string;
  outline: Outline;
  practiceDrag: number;
  bare: Entry;
  entries: readonly Entry[];
  notAiIds: ReadonlySet<string>;
  pressureDrag?: number | null;
  frictionDrag?: number | null;
  liftSwing?: number | null;
  officialDrag?: number | null;
  officialSpread?: number | null;
}): ShareResultData {
  const {
    playerName, outline, practiceDrag, bare, entries, notAiIds,
    pressureDrag = null, frictionDrag = null, liftSwing = null,
    officialDrag = null, officialSpread = null,
  } = params;
  const ladder = entries.filter(e => e !== bare).map(e => ({ name: e.name, drag: e.drag }));
  const { place, of } = placeOf(practiceDrag, ladder);
  const llms = entries
    .filter(e => e !== bare && !notAiIds.has(e.id))
    .sort((a, b) => a.drag - b.drag);
  const beatenLlms = llms.filter(e => practiceDrag < e.drag);
  const bestAi = llms[0];
  return {
    playerName: playerName.trim() || "You",
    outline,
    practiceDrag,
    bareDrag: bare.drag,
    pressureDrag,
    frictionDrag,
    liftSwing,
    officialDrag,
    officialSpread,
    place,
    of,
    beatenLlms,
    totalLlms: llms.length,
    bestAiName: bestAi ? shortModelName(bestAi.name) : "AI leader",
    bestAiDrag: bestAi ? bestAi.drag : practiceDrag,
  };
}

/** Picks up to `limit` distinct top-ranked beaten LLM names (strongest beaten models first). */
export function highlightBeatenNames(beaten: readonly Entry[], limit = 3): string[] {
  const seen = new Set<string>();
  const picked: string[] = [];
  for (const entry of beaten) {
    const clean = shortModelName(entry.name);
    if (!seen.has(clean)) {
      seen.add(clean);
      picked.push(clean);
      if (picked.length >= limit) break;
    }
  }
  return picked;
}

/** Builds a crisp, platform-safe post text (~210-260 chars, fits X, Bluesky, Threads, LinkedIn, Reddit, etc.). */
export function buildSharePost(data: ShareResultData, url: string = SITE_URL): string {
  const pct = Math.round(100 * (1 - data.practiceDrag / data.bareDrag));
  const saved = pct > 0 ? ` (${pct}% less drag than bare cargo)` : "";
  const official = data.officialDrag !== null && data.officialDrag !== undefined
    ? ` | Official GPU judge: ${data.officialDrag.toFixed(3)}`
    : "";
  const topNames = highlightBeatenNames(data.beatenLlms, 3);
  let llmLine: string;
  if (data.beatenLlms.length === 0) {
    llmLine = `Tested my fairing against ${data.totalLlms} AI designers in the browser wind tunnel.`;
  } else if (data.beatenLlms.length === data.totalLlms) {
    llmLine = `Beat all ${data.totalLlms} AI designers (including ${topNames.join(", ")}).`;
  } else {
    const sample = topNames.length > 0 ? ` (including ${topNames.join(", ")})` : "";
    llmLine = `Beat ${data.beatenLlms.length} of ${data.totalLlms} AI designers${sample}.`;
  }
  return `Rank #${data.place} of ${data.of} in Tunnel-Taught: drag ${data.practiceDrag.toFixed(3)}${saved}${official}.\n${llmLine}\nCan you beat my fairing? ${url}`;
}

/** Builds a GitHub Issue URL pre-filled with the score, playable link, and JSON outline for the open leaderboard. */
export function buildLeaderboardIssueUrl(data: ShareResultData, pageUrl: string = SITE_URL): string {
  const playable = shapeLink(pageUrl, data.outline);
  const title = `Leaderboard entry: ${data.playerName} (${data.officialDrag ? data.officialDrag.toFixed(3) + " official" : data.practiceDrag.toFixed(3) + " practice"})`;
  const lines = [
    `### Human Leaderboard Entry`,
    ``,
    `- **Name / handle:** ${data.playerName}`,
    `- **Practice drag (browser tunnel):** \`${data.practiceDrag.toFixed(4)}\` (rank #${data.place} of ${data.of})`,
    ...(data.officialDrag !== null && data.officialDrag !== undefined
      ? [`- **Official judge drag:** \`${data.officialDrag.toFixed(4)}\` (±${((data.officialSpread ?? 0) / 2).toFixed(4)})`]
      : [`- **Official judge drag:** *(pending official desk verification)*`]),
    `- **AI designers beaten:** ${data.beatenLlms.length} / ${data.totalLlms}`,
    `- **Playable link:** ${playable}`,
    ``,
    `#### Outline JSON (${data.outline.length} points)`,
    "```json",
    JSON.stringify(data.outline),
    "```",
  ];
  const params = new URLSearchParams({ title, body: lines.join("\n") });
  return `${REPO_ISSUES_URL}?${params.toString()}`;
}

/** Builds 1-click share URLs for every major social network, messaging app, and link aggregator. */
export function buildShareUrls(data: ShareResultData, postText: string, pageUrl: string = SITE_URL): ShareUrls {
  const enc = encodeURIComponent;
  const title = `Rank #${data.place} of ${data.of} in Tunnel-Taught (drag ${data.practiceDrag.toFixed(3)}, beat ${data.beatenLlms.length}/${data.totalLlms} AI designers)`;
  return {
    x: `https://x.com/intent/tweet?text=${enc(postText)}`,
    bluesky: `https://bsky.app/intent/compose?text=${enc(postText)}`,
    linkedin: `https://www.linkedin.com/feed/?shareActive=true&text=${enc(postText)}`,
    threads: `https://www.threads.net/intent/post?text=${enc(postText)}`,
    reddit: `https://www.reddit.com/submit?url=${enc(pageUrl)}&title=${enc(title)}`,
    hackernews: `https://news.ycombinator.com/submitlink?u=${enc(pageUrl)}&t=${enc(title)}`,
    whatsapp: `https://wa.me/?text=${enc(postText)}`,
    telegram: `https://t.me/share/url?url=${enc(pageUrl)}&text=${enc(postText.replace(pageUrl, "").trim())}`,
    email: `mailto:?subject=${enc(title)}&body=${enc(postText)}`,
    leaderboardIssue: buildLeaderboardIssueUrl(data, pageUrl),
  };
}

/**
 * Renders a 1200x630 editorial PNG score card onto `canvas`, showing rank, drag score, pressure vs friction
 * split, the actual sculpted fairing silhouette around the cargo, and the top AI designers beaten.
 */
export function renderShareCard(
  canvas: HTMLCanvasElement,
  data: ShareResultData,
  config: TunnelConfig,
  flowSnapshot: HTMLCanvasElement | null = null,
): void {
  const W = 1200, H = 630;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const PAPER = "#faf8f5", CARD = "#f4f1ea", INK = "#141619", SOFT = "#5c5e62";
  const RULE = "#d5d0c5", YOU = "#b4380b", COLD = "#1f4e9c", BETTER = "#1f6f54", FRIC = "#8c6d46";

  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, W, H);

  // Outer editorial hairline border.
  ctx.strokeStyle = INK;
  ctx.lineWidth = 2;
  ctx.strokeRect(24, 24, W - 48, H - 48);

  // Header strip.
  ctx.fillStyle = SOFT;
  ctx.font = '600 18px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  ctx.fillText("TUNNEL-TAUGHT  ·  2D LATTICE-BOLTZMANN WIND TUNNEL", 56, 70);

  ctx.textAlign = "right";
  ctx.fillStyle = INK;
  ctx.font = '500 18px ui-monospace, "Cascadia Mono", Consolas, monospace';
  ctx.fillText("zuhalsicimkaradavut.com/tunnel-taught", W - 56, 70);

  ctx.strokeStyle = RULE;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(56, 88);
  ctx.lineTo(W - 56, 88);
  ctx.stroke();

  // Left column: player badge, huge drag readout, rank, and beaten LLMs.
  const leftX = 56;
  ctx.textAlign = "left";
  ctx.fillStyle = SOFT;
  ctx.font = '600 16px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  const judgeTag = data.officialDrag !== null && data.officialDrag !== undefined
    ? `${data.playerName.toUpperCase()}  ·  OFFICIAL + PRACTICE SCORE`
    : `${data.playerName.toUpperCase()}  ·  PRACTICE TUNNEL SCORE`;
  ctx.fillText(judgeTag, leftX, 130);

  // Big drag number.
  const primaryDrag = data.officialDrag ?? data.practiceDrag;
  ctx.fillStyle = YOU;
  ctx.font = '700 84px ui-monospace, "Cascadia Mono", Consolas, monospace';
  ctx.fillText(primaryDrag.toFixed(3), leftX, 214);

  // Rank pill beside the drag number.
  const pillX = leftX + 292, pillY = 148, pillW = 200, pillH = 68;
  ctx.fillStyle = INK;
  ctx.fillRect(pillX, pillY, pillW, pillH);
  ctx.fillStyle = PAPER;
  ctx.font = '700 32px ui-monospace, "Cascadia Mono", Consolas, monospace';
  ctx.fillText(`#${data.place} / ${data.of}`, pillX + 18, pillY + 38);
  ctx.fillStyle = "#d8d3c5";
  ctx.font = '500 14px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  ctx.fillText("LEADERBOARD RANK", pillX + 18, pillY + 58);

  // Delta vs bare cargo.
  const pct = 100 * (data.practiceDrag / data.bareDrag - 1);
  const deltaText = Math.abs(pct) < 0.05
    ? "Same drag as bare cargo"
    : `${Math.abs(pct).toFixed(1)} % ${pct < 0 ? "less" : "more"} drag than bare cargo (${data.bareDrag.toFixed(3)})`;
  ctx.fillStyle = pct < 0 ? BETTER : INK;
  ctx.font = '600 21px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  ctx.fillText(deltaText, leftX, 252);

  // Optional pressure vs friction bar.
  let nextY = 286;
  if (
    typeof data.pressureDrag === "number" && Number.isFinite(data.pressureDrag)
    && typeof data.frictionDrag === "number" && Number.isFinite(data.frictionDrag)
    && data.practiceDrag > 0
  ) {
    const barW = 492, barH = 10;
    const pShare = Math.max(0, Math.min(1, data.pressureDrag / data.practiceDrag));
    ctx.fillStyle = COLD;
    ctx.fillRect(leftX, nextY, barW * pShare, barH);
    ctx.fillStyle = FRIC;
    ctx.fillRect(leftX + barW * pShare, nextY, barW * (1 - pShare), barH);
    ctx.fillStyle = SOFT;
    ctx.font = '500 16px ui-monospace, "Cascadia Mono", Consolas, monospace';
    const wake = typeof data.liftSwing === "number" && data.liftSwing > 0.01
      ? ` · Shedding ±${data.liftSwing.toFixed(2)}`
      : " · Steady wake";
    ctx.fillText(
      `Pressure ${Math.round(pShare * 100)}% · Friction ${Math.round((1 - pShare) * 100)}%${wake}`,
      leftX,
      nextY + 32,
    );
    nextY += 62;
  }

  // Beaten AI designers section.
  ctx.fillStyle = INK;
  ctx.font = '600 26px "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif';
  const beatHead = data.beatenLlms.length === data.totalLlms
    ? `Beat all ${data.totalLlms} AI designers`
    : `Beat ${data.beatenLlms.length} of ${data.totalLlms} AI designers`;
  ctx.fillText(beatHead, leftX, nextY + 12);

  // Chips of top beaten LLMs.
  const chips = highlightBeatenNames(data.beatenLlms, 6);
  let chipX = leftX, chipY = nextY + 32;
  const maxRight = 560;
  ctx.font = '500 15px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  if (chips.length === 0) {
    ctx.fillStyle = SOFT;
    ctx.fillText(`Keep sculpting to beat ${data.bestAiName} (${data.bestAiDrag.toFixed(3)})`, leftX, chipY + 20);
  } else {
    for (const name of chips) {
      const label = "✓ " + name;
      const w = Math.ceil(ctx.measureText(label).width) + 22;
      if (chipX + w > maxRight) {
        chipX = leftX;
        chipY += 38;
      }
      if (chipY > 510) break;
      ctx.fillStyle = CARD;
      ctx.fillRect(chipX, chipY, w, 30);
      ctx.strokeStyle = BETTER;
      ctx.lineWidth = 1.2;
      ctx.strokeRect(chipX, chipY, w, 30);
      ctx.fillStyle = BETTER;
      ctx.fillText(label, chipX + 10, chipY + 20);
      chipX += w + 8;
    }
    const extra = data.beatenLlms.length - chips.length;
    if (extra > 0 && chipY <= 510) {
      const more = `+${extra} more`;
      const mw = Math.ceil(ctx.measureText(more).width) + 18;
      if (chipX + mw > maxRight) {
        chipX = leftX;
        chipY += 38;
      }
      if (chipY <= 510) {
        ctx.fillStyle = SOFT;
        ctx.fillText(more, chipX + 6, chipY + 20);
      }
    }
  }

  // Right column: framed wind-tunnel wake + silhouette of the fairing around cargo.
  const boxX = 590, boxY = 122, boxW = 554, boxH = 408;
  ctx.fillStyle = CARD;
  ctx.fillRect(boxX, boxY, boxW, boxH);

  const pad = 28;
  const worldW = config.xMax - config.xMin;
  const worldH = config.yMax * 2;
  const scale = Math.min((boxW - 2 * pad) / worldW, (boxH - 2 * pad) / worldH);
  const cx = boxX + boxW / 2 - ((config.xMin + config.xMax) / 2) * scale;
  const cy = boxY + boxH / 2;
  const map = ([x, y]: readonly [number, number]): [number, number] => [cx + x * scale, cy - y * scale];

  // Composite live WebGPU / CPU fluid-wake snapshot when available, aligned to tunnel coordinates.
  let drewLiveWake = false;
  if (flowSnapshot && flowSnapshot.width > 0 && flowSnapshot.height > 0) {
    const srcScaleX = flowSnapshot.width / config.length;
    const srcScaleY = flowSnapshot.height / config.height;
    const txLeft = (boxX - cx) / scale;
    const txRight = (boxX + boxW - cx) / scale;
    const tyTop = (cy - boxY) / scale;
    const tyBottom = (cy - (boxY + boxH)) / scale;
    const sx = Math.max(0, (txLeft + config.centre) * srcScaleX);
    const sy = Math.max(0, flowSnapshot.height - (tyTop + config.height / 2) * srcScaleY);
    const sw = Math.min(flowSnapshot.width - sx, (txRight - txLeft) * srcScaleX);
    const sh = Math.min(flowSnapshot.height - sy, (tyTop - tyBottom) * srcScaleY);
    if (sw > 4 && sh > 4) {
      try {
        ctx.save();
        ctx.beginPath();
        ctx.rect(boxX + 1, boxY + 1, boxW - 2, boxH - 2);
        ctx.clip();
        ctx.drawImage(flowSnapshot, sx, sy, sw, sh, boxX, boxY, boxW, boxH);
        ctx.restore();
        drewLiveWake = true;
      } catch {
        ctx.restore();
      }
    }
  }

  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.5;
  ctx.strokeRect(boxX, boxY, boxW, boxH);

  // Subtle coordinate grid inside silhouette panel.
  ctx.strokeStyle = "rgba(23, 24, 26, 0.08)";
  ctx.lineWidth = 1;
  for (let gx = Math.ceil(config.xMin); gx <= Math.floor(config.xMax); gx++) {
    const [sx] = map([gx, 0]);
    ctx.beginPath();
    ctx.moveTo(sx, boxY + 8);
    ctx.lineTo(sx, boxY + boxH - 8);
    ctx.stroke();
  }
  for (let gy = -Math.floor(config.yMax); gy <= Math.floor(config.yMax); gy++) {
    const [, sy] = map([0, gy]);
    ctx.beginPath();
    ctx.moveTo(boxX + 8, sy);
    ctx.lineTo(boxX + boxW - 8, sy);
    ctx.stroke();
  }

  // Dashed build box.
  const [b1x, b1y] = map([config.xMin, config.yMax]);
  const [b2x, b2y] = map([config.xMax, -config.yMax]);
  ctx.setLineDash([6, 6]);
  ctx.strokeStyle = "rgba(23, 24, 26, 0.35)";
  ctx.lineWidth = 1.2;
  ctx.strokeRect(b1x, b1y, b2x - b1x, b2y - b1y);
  ctx.setLineDash([]);

  // Decorative wake streamlines behind the body when no live fluid snapshot was supplied.
  if (!drewLiveWake) {
    const [, axisY] = map([0, 0]);
    ctx.strokeStyle = "rgba(31, 78, 156, 0.25)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(boxX + 20, axisY - 56);
    ctx.bezierCurveTo(cx - 40, axisY - 56, cx + 10, axisY - 76, boxX + boxW - 24, axisY - 40);
    ctx.stroke();
    ctx.strokeStyle = "rgba(180, 56, 11, 0.25)";
    ctx.beginPath();
    ctx.moveTo(boxX + 20, axisY + 56);
    ctx.bezierCurveTo(cx - 40, axisY + 56, cx + 10, axisY + 76, boxX + boxW - 24, axisY + 40);
    ctx.stroke();
  }

  // Fairing polygon.
  if (data.outline.length >= 3) {
    ctx.beginPath();
    data.outline.forEach((pt, idx) => {
      const [sx, sy] = map(pt);
      if (idx === 0) ctx.moveTo(sx, sy);
      else ctx.lineTo(sx, sy);
    });
    ctx.closePath();
    ctx.fillStyle = "rgba(23, 24, 26, 0.88)";
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = INK;
    ctx.stroke();
  }

  // Cargo circle inside the fairing.
  const [ox, oy] = map([0, 0]);
  ctx.beginPath();
  ctx.arc(ox, oy, CARGO_RADIUS * scale, 0, 2 * Math.PI);
  ctx.strokeStyle = PAPER;
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.fillStyle = PAPER;
  ctx.font = '600 13px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("cargo", ox, oy);

  // Wind arrow label inside silhouette box.
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  ctx.fillStyle = SOFT;
  ctx.font = '500 15px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  ctx.fillText("wind →", boxX + 16, boxY + 28);
  ctx.textAlign = "right";
  ctx.font = '500 14px ui-monospace, "Cascadia Mono", Consolas, monospace';
  ctx.fillText(`${data.outline.length} points`, boxX + boxW - 16, boxY + boxH - 14);

  // Footer call-to-action.
  ctx.strokeStyle = RULE;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(56, H - 72);
  ctx.lineTo(W - 56, H - 72);
  ctx.stroke();

  ctx.textAlign = "left";
  ctx.fillStyle = INK;
  ctx.font = '600 18px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  ctx.fillText("Can you beat this fairing? Wrap the cargo in your browser.", 56, H - 42);
  ctx.textAlign = "right";
  ctx.fillStyle = SOFT;
  ctx.font = '500 16px ui-sans-serif, "Segoe UI", Helvetica, Arial, sans-serif';
  ctx.fillText(`AI leader: ${data.bestAiName} (${data.bestAiDrag.toFixed(3)})`, W - 56, H - 42);
}

/** Converts a rendered canvas to a PNG Blob for Web Share API, clipboard image copy, or download. */
export function canvasToPngBlob(canvas: HTMLCanvasElement): Promise<Blob | null> {
  return new Promise(resolve => canvas.toBlob(blob => resolve(blob), "image/png"));
}
