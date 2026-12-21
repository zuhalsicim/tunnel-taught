// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { defineConfig } from "vitest/config";

export default defineConfig({
  // Relative asset paths: the built site works from whatever folder it is served from.
  base: "./",
  // The weights of the drag guesser are plain numbers; the test reads them as an asset.
  assetsInclude: ["**/*.bin"],
  // Two pages: the race (index.html) and the break-in (break.html).
  build: { rollupOptions: { input: { race: "index.html", break: "break.html" } } },
  test: {
    projects: [
      // The generated outlines take two to three seconds. A busy machine needs more than the default five.
      { test: { name: "fast", include: ["tests/*.test.ts"], testTimeout: 30_000, css: true } },
      // Two full tunnel runs on the processor take about a minute.
      { test: { name: "slow", include: ["tests/slow/*.test.ts"], testTimeout: 300_000 } },
    ],
  },
});
