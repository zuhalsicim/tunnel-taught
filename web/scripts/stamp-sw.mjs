// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Appends every emitted file under dist/assets/ into dist/sw.js PRECACHE_URLS after `vite build`.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const distDir = new URL("../dist", import.meta.url);
const assetsDir = new URL("../dist/assets", import.meta.url);
const swPath = new URL("../dist/sw.js", import.meta.url);

const assets = readdirSync(assetsDir)
  .filter(name => !name.endsWith(".map"))
  .sort()
  .map(name => `./assets/${name}`);

const source = readFileSync(swPath, "utf8");
const marker = '  "./school/guesser.bin",\n];';
if (!source.includes(marker)) {
  throw new Error(`Expected PRECACHE_URLS marker not found in ${join("dist", "sw.js")}`);
}
const extra = assets.map(url => `  ${JSON.stringify(url)},`).join("\n");
const updated = source.replace(marker, `  "./school/guesser.bin",\n${extra}\n];`).replace(/\r\n/g, "\n");
writeFileSync(swPath, updated, "utf8");
