// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// "Can you beat the AI?": where a visitor's drag would stand among the designers, under each judge apart.
import type { Outline, Point, TunnelConfig } from "./tunnel/types.ts";

/** One designer's number on a ladder, and the name the page gives it. */
export interface Rung {
  name: string;
  drag: number;
}

/** Where a drag stands on a ladder of designers, least drag first. */
export interface Place {
  /** 1 for a drag below every rung. A tie goes to the designer, who was there first. */
  place: number;
  /** The rungs and the visitor. */
  of: number;
  /** The designer just ahead, with less drag, or null in first place. */
  ahead: Rung | null;
}

export function placeOf(drag: number, ladder: readonly Rung[]): Place {
  const sorted = [...ladder].sort((a, b) => a.drag - b.drag);
  const better = sorted.filter(rung => rung.drag <= drag);
  return { place: better.length + 1, of: sorted.length + 1, ahead: better.at(-1) ?? null };
}

/** What the official desk said: a score, or the reason it gave none. */
export type DeskAnswer =
  | { ok: true; drag: number; spread: number; judge: number }
  | { ok: false; error: string };

export const DESK = "https://zuhalsicim-tunnel-taught-desk.hf.space";
/** The desk's page on Hugging Face, where a visitor can paste an outline by hand. */
export const DESK_PAGE = "https://huggingface.co/spaces/ZuhalSicim/tunnel-taught-desk";
// A sleeping Space wakes in about a minute; a desk that has not answered after two is not going to.
const DESK_WAIT_MS = 120_000;

/**
 * Asks the official desk for the score of one outline, through Gradio's two-step call: the first request
 * queues the call, the second reads its stream of events until the last one. Hugging Face lends the card for
 * the visitor's own address, and its daily allowance for visitors who are not signed in is small; the desk's
 * refusal is passed on as it comes.
 */
export async function askDesk(outline: Outline | null, request: typeof fetch = fetch): Promise<DeskAnswer> {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), DESK_WAIT_MS);
  try {
    const queued = await request(DESK + "/gradio_api/call/score", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ data: [outline ? JSON.stringify(outline) : ""] }),
      signal: stop.signal,
    });
    if (!queued.ok) return { ok: false, error: "the desk answered " + queued.status };
    const { event_id: id } = await queued.json() as { event_id?: unknown };
    if (typeof id !== "string") return { ok: false, error: "the desk did not queue the call" };
    const events = await request(DESK + "/gradio_api/call/score/" + id, { signal: stop.signal });
    return readDeskEvents(await events.text());
  } catch {
    const error = stop.signal.aborted ? "the desk did not answer within two minutes" : "the desk could not be reached";
    return { ok: false, error };
  } finally {
    clearTimeout(timer);
  }
}

/** The answer in the stream of a finished call: its last event, "complete" with the judge's answer or "error". */
export function readDeskEvents(stream: string): DeskAnswer {
  let event = "", data = "";
  for (const line of stream.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data = line.slice(5).trim();
  }
  let payload: unknown;
  try {
    payload = JSON.parse(data);
  } catch {
    return { ok: false, error: "the desk sent no answer" };
  }
  if (event === "error") {
    const message = (payload as { error?: unknown } | null)?.error;
    return { ok: false, error: typeof message === "string" ? message : "the desk gave no reason" };
  }
  const answer = Array.isArray(payload) ? payload[0] as Record<string, unknown> | null : null;
  if (event !== "complete" || !answer) return { ok: false, error: "the desk sent no answer" };
  if (answer.ok !== true) return { ok: false, error: typeof answer.error === "string" ? answer.error : "no score" };
  const { drag, spread, judge } = answer;
  if (typeof drag !== "number" || typeof spread !== "number" || typeof judge !== "number") {
    return { ok: false, error: "the desk's answer has no drag" };
  }
  return { ok: true, drag, spread, judge };
}

// A shared shape travels in the part of the address after "#", which the browser keeps to itself: the
// server that hands out the page never sees it. Corners as "x,y" joined by ";", three decimals as the pen
// draws them.
const SHAPE_KEY = "shape=";

export function shapeLink(page: string, outline: Outline): string {
  return page.split("#")[0] + "#" + SHAPE_KEY + outline.map(([x, y]) => x + "," + y).join(";");
}

/**
 * The outline of a shared address, or null if the address carries none the pen could have drawn: at least
 * three and at most `maxVertices` corners, every one a finite number inside the build box. Whatever else
 * someone types after the "#" is not put into the tunnel.
 */
export function readShapeLink(hash: string, config: TunnelConfig): Outline | null {
  const text = hash.replace(/^#/, "");
  if (!text.startsWith(SHAPE_KEY)) return null;
  const corners = text.slice(SHAPE_KEY.length).split(";");
  if (corners.length < 3 || corners.length > config.maxVertices) return null;
  const outline: Point[] = [];
  for (const corner of corners) {
    const parts = corner.split(",");
    // Number("") is 0, so an empty part has to be refused before it is read.
    if (parts.length !== 2 || parts.some(part => part.trim() === "")) return null;
    const [x, y] = parts.map(Number);
    if (!(x >= config.xMin && x <= config.xMax && y >= -config.yMax && y <= config.yMax)) return null;
    outline.push([x, y]);
  }
  return outline;
}
