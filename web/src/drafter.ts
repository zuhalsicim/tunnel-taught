// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// The zoomed-in outline editor: a calm geometry sheet focused on the build box so visitors can
// move every vertex to 0.001 D, add/remove/smooth points, see live School drag guesses against the
// AI target, and send the finished fairing straight into the wind tunnel.
export { attachDrafter } from "./drafter/controller.ts";
export type { Drafter, DrafterHooks, DrafterTargets } from "./drafter/types.ts";
