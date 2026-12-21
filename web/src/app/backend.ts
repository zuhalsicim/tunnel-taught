// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { guess, picture, readGuesser, type Guesser } from "../school.ts";
import { TUNNEL } from "../tunnel/config.ts";
import { makeCpuTunnel } from "../tunnel/cpu.ts";
import { makeGpuTunnel } from "../tunnel/gpu.ts";
import { cellAt, type Field, type FlowSample } from "../tunnel/probe.ts";
import type { Outline, Point, Tunnel } from "../tunnel/types.ts";
import { makeCpuFlowPainter, type Projection } from "../view.ts";
import type { AppDom } from "./dom.ts";

export interface Backend {
  tunnel: Tunnel;
  paintFlow(field: Field): void;
  sample(i: number, j: number): Promise<FlowSample>;
  computedOn: string;
}

const GUESSER_WAIT_MS = 5000;
const FIELD_KEYS: Record<Field, string> = {
  swirl: "Swirl: warm turns counter-clockwise, cold clockwise.",
  speed: "Speed: the darker, the faster.",
  pressure: "Pressure, averaged over a vortex's passing: warm above the air beside the tunnel's edge, cold below.",
};
const PROBE_HELP = "Point at the tunnel, or tap it, to read the flow there.";
const PROBE_MS = 150;

export async function openBackend(
  flowCanvas: HTMLCanvasElement,
  viewCanvas: HTMLCanvasElement,
  ctx: CanvasRenderingContext2D,
): Promise<Backend> {
  const forceCpu = new URLSearchParams(location.search).has("cpu");
  const gpu = forceCpu ? null : await makeGpuTunnel(TUNNEL, flowCanvas).catch(() => null);
  if (gpu) {
    flowCanvas.hidden = false;
    return {
      tunnel: gpu,
      paintFlow: field => {
        gpu.render(field);
        ctx.clearRect(0, 0, viewCanvas.width, viewCanvas.height);
      },
      sample: gpu.sample,
      computedOn: " The flow is computed on your graphics card (WebGPU).",
    };
  }
  const cpu = makeCpuTunnel(TUNNEL);
  return {
    tunnel: cpu,
    paintFlow: makeCpuFlowPainter(cpu, ctx, TUNNEL),
    sample: (i, j) => Promise.resolve(cpu.sample(i, j)),
    computedOn: " Your browser has no WebGPU, so the flow is computed on the processor and takes about a minute per shape.",
  };
}

export async function loadGuesser(): Promise<{ model: Guesser; weights: Float32Array } | null> {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), GUESSER_WAIT_MS);
  try {
    const response = await fetch("./school/guesser.bin", { signal: stop.signal });
    if (!response.ok) return null;
    const weights = new Float32Array(await response.arrayBuffer());
    return { model: readGuesser(weights), weights };
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export function guessOutline(guesser: Guesser | null, outline: Outline | null): number | null {
  return guesser ? guess(guesser, picture(outline)) : null;
}

/** Two decimals, and 0.00 for a value that rounds to it from below. */
export function two(value: number): string {
  return (Math.abs(value) < 0.005 ? 0 : value).toFixed(2);
}

export function formatProbeReading(field: Field, at: Point, flow: FlowSample): string {
  const where = "x " + two(at[0]) + ", y " + two(at[1]) + ": ";
  if (flow.solid) return where + "inside the body.";
  if (field === "speed") return where + "speed " + two(flow.speed) + " times the wind.";
  if (field === "pressure") {
    return where + "pressure coefficient " + two(flow.pressure)
      + (flow.pressure >= 0 ? ", above" : ", below") + " the air at the tunnel's edge.";
  }
  const way = Math.abs(flow.swirl) < 0.05 ? "" : flow.swirl > 0 ? ", counter-clockwise" : ", clockwise";
  return where + "swirl " + two(flow.swirl) + " wind speeds per diameter" + way + ".";
}

export function createFlowProbe(
  dom: AppDom,
  ctx: CanvasRenderingContext2D,
  projection: Projection,
  sample: (i: number, j: number) => Promise<FlowSample>,
  isGestureActive: () => boolean,
) {
  let field: Field = "swirl";
  let probeAt: Point | null = null;
  let probeMarked = false;
  let probeOut = false;
  let probeAsked = -Infinity;

  function showField(): void {
    field = (Object.keys(dom.fieldInputs) as Field[]).find(name => dom.fieldInputs[name].checked) ?? field;
    dom.fieldKey.textContent = FIELD_KEYS[field];
    probeAsked = -Infinity;
  }
  for (const input of Object.values(dom.fieldInputs)) {
    input.addEventListener("change", () => {
      if (input.checked) showField();
    });
  }
  showField();

  function aim(event: PointerEvent): void {
    if (isGestureActive()) return;
    const box = dom.viewCanvas.getBoundingClientRect();
    probeAt = projection.toTunnel(
      (event.clientX - box.left) * dom.viewCanvas.width / box.width,
      (event.clientY - box.top) * dom.viewCanvas.height / box.height,
    );
    probeMarked = event.pointerType !== "mouse";
  }
  dom.viewCanvas.addEventListener("pointermove", aim);
  dom.viewCanvas.addEventListener("pointerdown", aim);
  dom.viewCanvas.addEventListener("pointerleave", event => {
    if (event.pointerType !== "mouse") return;
    probeAt = null;
    dom.probeLine.textContent = PROBE_HELP;
  });

  function readProbe(now: number): void {
    const at = probeAt;
    if (!at || probeOut || now - probeAsked < PROBE_MS) return;
    probeOut = true;
    probeAsked = now;
    const { i, j } = cellAt(TUNNEL, at);
    sample(i, j).then(flow => {
      if (probeAt) dom.probeLine.textContent = formatProbeReading(field, at, flow);
    }, () => {
      // A lost device refuses the read, and the status line says so.
    }).finally(() => {
      probeOut = false;
    });
  }

  function paintProbe(): void {
    if (!probeAt || !probeMarked) return;
    const [x, y] = projection.toCanvas(probeAt);
    const scale = dom.viewCanvas.width / dom.viewCanvas.getBoundingClientRect().width;
    ctx.beginPath();
    ctx.arc(x, y, 6 * scale, 0, 2 * Math.PI);
    ctx.moveTo(x - 10 * scale, y);
    ctx.lineTo(x + 10 * scale, y);
    ctx.moveTo(x, y - 10 * scale);
    ctx.lineTo(x, y + 10 * scale);
    ctx.lineWidth = 1.5 * scale;
    ctx.strokeStyle = "rgba(23,24,26,0.8)";
    ctx.stroke();
  }

  return {
    currentField: () => field,
    readProbe,
    paintProbe,
  };
}
