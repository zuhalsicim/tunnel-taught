// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Import and export of Tunnel-Taught fairing designs (JSON, raw coordinate arrays, CSV/DAT, and #shape links).
// Pure parsing and serialization live here with no page coupling so they can be tested thoroughly.
import { holdsCargo, isSimple } from "./edit.ts";
import type { Outline, Point, TunnelConfig } from "./tunnel/types.ts";

export const DESIGN_FORMAT = "tunnel-taught-design";
export const DESIGN_VERSION = 1;
export const MAX_IMPORT_BYTES = 512 * 1024;
const MAX_NAME_LENGTH = 48;

export interface DesignExportMeta {
  name?: string | null;
  practiceDrag?: number | null;
  schoolGuess?: number | null;
}

export interface ImportedDesign {
  points: Point[];
  name: string | null;
}

export type ParseDesignResult =
  | { ok: true; design: ImportedDesign }
  | { ok: false; error: string };

function cleanName(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const trimmed = raw.replace(/\s+/g, " ").trim().slice(0, MAX_NAME_LENGTH);
  return trimmed.length > 0 ? trimmed : null;
}

function nameFromFilename(filename: string): string | null {
  const base = filename.replace(/\.[^.]+$/, "").replace(/^tunnel-taught[-_]+/i, "").replace(/[-_]+/g, " ");
  return cleanName(base);
}

/** Builds a clean download filename like "tunnel-taught-my-fairing.json". */
export function exportFileName(name: string | null | undefined, ext: "json" | "csv"): string {
  const slug = (name ?? "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
  return `tunnel-taught-${slug || "design"}.${ext}`;
}

/** Serializes a fairing outline as a self-describing Tunnel-Taught JSON file. */
export function serializeDesignJson(outline: Outline, meta: DesignExportMeta = {}): string {
  const info: Record<string, unknown> = {
    pointsCount: outline.length,
    exportedAt: new Date().toISOString(),
  };
  if (typeof meta.practiceDrag === "number" && Number.isFinite(meta.practiceDrag)) {
    info.practiceDrag = Number(meta.practiceDrag.toFixed(4));
  }
  if (typeof meta.schoolGuess === "number" && Number.isFinite(meta.schoolGuess)) {
    info.schoolGuess = Number(meta.schoolGuess.toFixed(4));
  }
  const payload = {
    format: DESIGN_FORMAT,
    version: DESIGN_VERSION,
    name: cleanName(meta.name) ?? "Tunnel-Taught design",
    points: outline.map(([x, y]) => [x + 0, y + 0]),
    meta: info,
  };
  return JSON.stringify(payload, null, 2) + "\n";
}

/** Serializes a fairing outline as a two-column CSV file (x,y in cargo diameters). */
export function serializeDesignCsv(outline: Outline, name?: string | null): string {
  const header = cleanName(name);
  const lines: string[] = [];
  if (header) lines.push(`# ${header}`);
  lines.push("x,y");
  for (const [x, y] of outline) {
    lines.push(`${x + 0},${y + 0}`);
  }
  return lines.join("\n") + "\n";
}

function asPoint(item: unknown): Point | null {
  if (Array.isArray(item) && item.length === 2) {
    const x = Number(item[0]), y = Number(item[1]);
    if (typeof item[0] === "number" && typeof item[1] === "number" && Number.isFinite(x) && Number.isFinite(y)) {
      return [x + 0, y + 0];
    }
    return null;
  }
  if (item && typeof item === "object") {
    const record = item as Record<string, unknown>;
    if (typeof record.x === "number" && typeof record.y === "number"
      && Number.isFinite(record.x) && Number.isFinite(record.y)) {
      return [record.x + 0, record.y + 0];
    }
  }
  return null;
}

function parseJsonDesign(text: string): { points: Point[]; name: string | null } | { error: string } {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { error: "Could not read JSON. Check brackets, commas, and numbers." };
  }
  let rawPoints: unknown = null;
  let name: string | null = null;
  if (Array.isArray(parsed)) {
    rawPoints = parsed;
  } else if (parsed && typeof parsed === "object") {
    const obj = parsed as Record<string, unknown>;
    rawPoints = Array.isArray(obj.points) ? obj.points : Array.isArray(obj.outline) ? obj.outline : null;
    name = cleanName(obj.name);
  }
  if (!Array.isArray(rawPoints)) {
    return { error: "JSON must be an array of [x, y] points or an object with a \"points\" array." };
  }
  const points: Point[] = [];
  for (let i = 0; i < rawPoints.length; i++) {
    const pt = asPoint(rawPoints[i]);
    if (!pt) return { error: `Entry ${i + 1} is not a valid [x, y] coordinate pair.` };
    points.push(pt);
  }
  return { points, name };
}

function parseSharePairs(pairsText: string): { points: Point[]; name: string | null } | { error: string } {
  const chunks = pairsText.split(";").map(s => s.trim()).filter(Boolean);
  const points: Point[] = [];
  for (let i = 0; i < chunks.length; i++) {
    const parts = chunks[i].split(",");
    if (parts.length !== 2 || parts.some(p => p.trim() === "")) {
      return { error: `Coordinate ${i + 1} in the shape link is not a valid x,y pair.` };
    }
    const x = Number(parts[0]), y = Number(parts[1]);
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      return { error: `Coordinate ${i + 1} in the shape link is not a finite number.` };
    }
    points.push([x + 0, y + 0]);
  }
  return { points, name: null };
}

function parsePairLine(line: string): Point | null {
  // Accept comma, semicolon, tab, or space-separated x y pairs.
  const parts = line.includes(",")
    ? line.split(",").map(s => s.trim())
    : line.includes(";")
      ? line.split(";").map(s => s.trim())
      : line.trim().split(/\s+/);
  if (parts.length !== 2 || parts[0] === "" || parts[1] === "") return null;
  const x = Number(parts[0]), y = Number(parts[1]);
  if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
  return [x + 0, y + 0];
}

function parseTableDesign(text: string): { points: Point[]; name: string | null } | { error: string } {
  const rawLines = text.split(/\r?\n/);
  let name: string | null = null;
  const dataLines: string[] = [];
  for (const rawLine of rawLines) {
    const trimmed = rawLine.trim();
    if (!trimmed) continue;
    if (trimmed.startsWith("#") || trimmed.startsWith("//")) {
      if (!name) {
        const note = trimmed.replace(/^(?:#+|\/\/)\s*/, "");
        if (note && !/^x\s*[,;\s]\s*y$/i.test(note)) name = cleanName(note);
      }
      continue;
    }
    dataLines.push(trimmed);
  }
  if (dataLines.length === 0) return { error: "No coordinates found." };

  const points: Point[] = [];
  let start = 0;
  // Allow a single non-numeric header row (e.g., "x,y" or a .dat airfoil name).
  if (parsePairLine(dataLines[0]) === null) {
    const header = dataLines[0];
    if (!name && !/^x\s*[,;\s]\s*y$/i.test(header)) name = cleanName(header);
    start = 1;
  }
  for (let i = start; i < dataLines.length; i++) {
    const pt = parsePairLine(dataLines[i]);
    if (!pt) return { error: `Line ${i + 1} ("${dataLines[i].slice(0, 30)}") is not a valid x, y pair.` };
    points.push(pt);
  }
  return { points, name };
}

function cleanPolygon(raw: readonly Point[]): Point[] {
  const out: Point[] = [];
  for (const pt of raw) {
    const prev = out[out.length - 1];
    if (prev && Math.hypot(pt[0] - prev[0], pt[1] - prev[1]) <= 1e-9) continue;
    out.push([pt[0] + 0, pt[1] + 0]);
  }
  if (out.length >= 4) {
    const first = out[0], last = out[out.length - 1];
    if (Math.hypot(first[0] - last[0], first[1] - last[1]) <= 1e-9) {
      out.pop();
    }
  }
  return out;
}

/**
 * Parses and validates a design from JSON, raw [[x, y], ...], CSV/DAT coordinates, or a #shape=... link.
 * Rejects any outline that leaves the build box, crosses itself, exceeds maxVertices, or cuts the cargo.
 */
export function parseDesign(
  raw: string,
  config: TunnelConfig,
  fallbackName: string | null = null,
): ParseDesignResult {
  const trimmed = raw.trim();
  if (!trimmed) return { ok: false, error: "Nothing to import. Pick a file or paste coordinates." };

  let extracted: { points: Point[]; name: string | null } | { error: string };
  if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
    extracted = parseJsonDesign(trimmed);
  } else {
    const shapeMatch = trimmed.match(/(?:^|#|\?)shape=([^\s]+)/i);
    if (shapeMatch) {
      extracted = parseSharePairs(shapeMatch[1]);
    } else if (!trimmed.includes("\n") && trimmed.includes(";") && trimmed.includes(",")) {
      extracted = parseSharePairs(trimmed);
    } else {
      extracted = parseTableDesign(trimmed);
    }
  }
  if ("error" in extracted) return { ok: false, error: extracted.error };

  const points = cleanPolygon(extracted.points);
  if (points.length < 3) {
    return { ok: false, error: "A design needs at least 3 distinct points." };
  }
  if (points.length > config.maxVertices) {
    return {
      ok: false,
      error: `Too many points (${points.length}); the tunnel allows at most ${config.maxVertices}.`,
    };
  }
  for (let i = 0; i < points.length; i++) {
    const [x, y] = points[i];
    if (!(x >= config.xMin && x <= config.xMax && y >= -config.yMax && y <= config.yMax)) {
      return {
        ok: false,
        error: `Point ${i + 1} (${x}, ${y}) lies outside the build box [${config.xMin}, ${config.xMax}] × [-${config.yMax}, ${config.yMax}].`,
      };
    }
  }
  if (!isSimple(points)) {
    return { ok: false, error: "This outline crosses itself." };
  }
  if (!holdsCargo(points)) {
    return { ok: false, error: "This outline must wrap around the whole cargo circle (radius 0.5 at 0, 0)." };
  }

  return {
    ok: true,
    design: {
      points,
      name: extracted.name ?? cleanName(fallbackName),
    },
  };
}

/** Reads and validates an uploaded design file from disk. */
export async function readDesignFile(file: File, config: TunnelConfig): Promise<ParseDesignResult> {
  if (file.size > MAX_IMPORT_BYTES) {
    return { ok: false, error: "That file is too large (max 512 KB)." };
  }
  let text: string;
  try {
    text = await file.text();
  } catch {
    return { ok: false, error: "Could not read that file." };
  }
  return parseDesign(text, config, nameFromFilename(file.name));
}

/** Triggers a browser file download for a serialized design. */
export function downloadTextFile(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
