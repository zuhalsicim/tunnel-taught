// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import type { TunnelConfig } from "./types.ts";

/** The settings of the practice judge of the exam. Changing any of them changes the scores. */
export const TUNNEL: TunnelConfig = {
  length: 20,
  height: 10,
  centre: 5,
  n: 12,
  re: 100,
  u: 0.06,
  flowThroughs: 8,
  dampingLength: 3,
  xMin: -3,
  xMax: 9,
  yMax: 2,
  maxVertices: 64,
};
