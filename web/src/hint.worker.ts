// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Works out the "where to push" hint away from the page: each guess takes tens of milliseconds, and a
// shape of 32 corners needs 64 of them. One corner at a time, so a newer shape stops an older job at once.
import { sensitivity, type Push } from "./hint.ts";
import { guess, picture, readGuesser, type Guesser } from "./school.ts";
import type { Outline, TunnelConfig } from "./tunnel/types.ts";

/** What the page sends: the guesser's numbers once, then a job for each shape. */
export type HintRequest =
  | { weights: Float32Array }
  | { job: number; outline: Outline; partners: number[] | null; config: TunnelConfig };

/** What comes back: what the guesser says about pushing one corner. */
export interface HintAnswer {
  job: number;
  index: number;
  value: Push | null;
}

let model: Guesser | null = null;
let latest = 0;

function work(job: number, outline: Outline, partners: number[] | null, config: TunnelConfig, index: number): void {
  if (job !== latest || !model || index >= outline.length) return;
  const guesser = model;
  const value = sensitivity(outline, index, partners, shape => guess(guesser, picture(shape)), config);
  postMessage({ job, index, value } satisfies HintAnswer);
  // The next corner after a turn of the event loop, where a message about a newer shape can arrive.
  setTimeout(() => work(job, outline, partners, config, index + 1), 0);
}

addEventListener("message", (event: MessageEvent<HintRequest>) => {
  const request = event.data;
  if ("weights" in request) {
    model = readGuesser(request.weights);
    return;
  }
  latest = request.job;
  work(request.job, request.outline, request.partners, request.config, 0);
});
