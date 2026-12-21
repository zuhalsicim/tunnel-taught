// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// The same tunnel as cpu.ts, as a WebGPU compute program in single precision.
// One GPU step is "stream, boundary rules, collide" in a single pass (step.wgsl). Forces are summed
// per row on the GPU (reduce.wgsl) and read back once per block of steps, so the drag is known
// per block, not per step.
import { latticeOf, rasterise, wallLinks } from "./lattice.ts";
import reduceShader from "./reduce.wgsl?raw";
import averageShader from "./average.wgsl?raw";
import { blendAfter, edgeRows, pressureCoefficient, sampleFlow, type Field, type FlowSample } from "./probe.ts";
import { scoreRun } from "./score.ts";
import stepShader from "./step.wgsl?raw";
import type { Health, Outline, Score, Tunnel, TunnelConfig } from "./types.ts";
import viewShader from "./view.wgsl?raw";

export interface GpuTunnel extends Tunnel {
  /** Draws one picture of the flow on the canvas. */
  render(field: Field): void;
  /** Reads the flow at cell (i, j) back from the card: i along the wind from the inlet, j up from the bottom. */
  sample(i: number, j: number): Promise<FlowSample>;
  /** Releases GPU buffers, unconfigures the canvas context, and destroys the device. */
  destroy(): void;
}

// Lattice directions and weights, in the order the shaders use.
const CX = [0, 1, 0, -1, 0, 1, -1, -1, 1];
const CY = [0, 0, 1, 0, -1, 1, 1, -1, -1];
const WEIGHTS = [4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36];

// Two more blocks a frame while fewer than three wait for their read-back: a full measurement
// takes about eight seconds and the queue cannot run away from the display.
const BLOCKS_PER_FRAME = 2, PENDING_LIMIT = 3;
// Steps per frame that keep the flow moving on screen once the measurement is over.
const IDLE_STEPS_PER_FRAME = 16;

async function compileCheckedShader(device: GPUDevice, label: string, code: string): Promise<GPUShaderModule> {
  device.pushErrorScope("validation");
  const module = device.createShaderModule({ label, code });
  const [info, scopeError] = await Promise.all([
    typeof module.getCompilationInfo === "function"
      ? module.getCompilationInfo()
      : Promise.resolve({ messages: [] as readonly GPUCompilationMessage[] }),
    device.popErrorScope(),
  ]);
  const compileError = info.messages.find(msg => msg.type === "error");
  if (compileError) {
    throw new Error(`WGSL compilation error in ${label} (line ${compileError.lineNum}): ${compileError.message}`);
  }
  if (scopeError) {
    throw new Error(`WebGPU shader validation error in ${label}: ${scopeError.message}`);
  }
  return module;
}

/** Resolves to null when the browser or the machine has no WebGPU, or when shader/pipeline validation fails. */
export async function makeGpuTunnel(config: TunnelConfig, canvas: HTMLCanvasElement): Promise<GpuTunnel | null> {
  if (typeof navigator === "undefined" || !navigator.gpu) return null;
  let device: GPUDevice | null = null;
  try {
    const adapter = await navigator.gpu.requestAdapter({ powerPreference: "high-performance" });
    if (!adapter) return null;
    const context = canvas.getContext("webgpu");
    if (!context) return null;
    device = await adapter.requestDevice();
    const format = navigator.gpu.getPreferredCanvasFormat();
    return await buildTunnel(config, device, context, format);
  } catch {
    try {
      device?.destroy();
    } catch {
      // Device teardown after driver refusal needs no further action.
    }
    return null;
  }
}

async function buildTunnel(
  config: TunnelConfig,
  device: GPUDevice,
  context: GPUCanvasContext,
  format: GPUTextureFormat,
): Promise<GpuTunnel> {
  const { nx, ny, omegaEven, omegaOdd, dampingCells, thicker, forceToCoefficient } = latticeOf(config);
  const cells = nx * ny, U = config.u;
  // Steps per force read-back. Even, so that every block ends with the state back in the first buffer.
  const block = Math.max(8, 2 * Math.round(config.n * 4 / 3));
  const blocks = Math.ceil(config.flowThroughs * nx / U / block), steps = blocks * block;

  const { STORAGE, UNIFORM, COPY_SRC, COPY_DST, MAP_READ } = GPUBufferUsage;
  const WORD = 4;   // bytes in an f32 or u32
  const ROW_BYTES = 4 * WORD * ny;

  const allocatedBuffers: GPUBuffer[] = [];
  let configured = false;
  const trackBuffer = (descriptor: GPUBufferDescriptor): GPUBuffer => {
    const buffer = device.createBuffer(descriptor);
    allocatedBuffers.push(buffer);
    return buffer;
  };
  const cleanup = (): void => {
    for (const buffer of allocatedBuffers) {
      try {
        buffer.destroy();
      } catch {
        // Ignore already-destroyed buffers.
      }
    }
    if (configured) {
      try {
        context.unconfigure();
      } catch {
        // Ignore unconfigure failure on lost context.
      }
      configured = false;
    }
    try {
      device.destroy();
    } catch {
      // Ignore already-destroyed device.
    }
  };

  try {
    // Validate every shader module explicitly before building pipelines: createShaderModule does not throw on bad WGSL.
    const stepModule = await compileCheckedShader(device, "step.wgsl", stepShader);
    const reduceModule = await compileCheckedShader(device, "reduce.wgsl", reduceShader);
    const averageModule = await compileCheckedShader(device, "average.wgsl", averageShader);
    const viewModule = await compileCheckedShader(device, "view.wgsl", viewShader);

    device.pushErrorScope("out-of-memory");
    device.pushErrorScope("validation");

    context.configure({ device, format, alphaMode: "opaque" });
    configured = true;

    // The probe copies a few cells out of the first buffer: it holds the state after every whole block.
    const stateA = trackBuffer({ size: 9 * WORD * cells, usage: STORAGE | COPY_DST | COPY_SRC });
    const stateB = trackBuffer({ size: 9 * WORD * cells, usage: STORAGE | COPY_DST });
    const solidBuffer = trackBuffer({ size: WORD * cells, usage: STORAGE | COPY_DST });
    const forceBuffer = trackBuffer({ size: 4 * WORD * cells, usage: STORAGE | COPY_DST });
    const rowsBuffer = trackBuffer({ size: ROW_BYTES, usage: STORAGE | COPY_SRC });
    const paramsBuffer = trackBuffer({ size: 40, usage: UNIFORM | COPY_DST });
    // The pressure picture (see probe.ts): the averaged density excess per cell, its mean over the edge rows per
    // column, and the grid size with the weight of the newest density and the number of edge rows.
    const meanBuffer = trackBuffer({ size: WORD * cells, usage: STORAGE | COPY_DST | COPY_SRC });
    const referenceBuffer = trackBuffer({ size: WORD * nx, usage: STORAGE | COPY_SRC });
    const averageBuffer = trackBuffer({ size: 4 * WORD, usage: UNIFORM | COPY_DST });
    const averageParams = new ArrayBuffer(4 * WORD);
    new Uint32Array(averageParams, 0, 2).set([nx, ny]);
    new Uint32Array(averageParams, 3 * WORD, 1)[0] = edgeRows(config);

    // The `Params` struct of the shaders: the grid size as two integers, then as floats the wind
    // speed, the two relaxation rates at the inlet, the view mode (0 swirl, 1 speed, 2 pressure), the cells per cargo
    // diameter, an unused word, the cells of the damping stretch and how much thicker the air gets there.
    const params = new ArrayBuffer(40);
    const paramInts = new Uint32Array(params), paramFloats = new Float32Array(params);
    const MODES: Record<Field, number> = { swirl: 0, speed: 1, pressure: 2 };
    function writeParams(field: Field): void {
      paramInts[0] = nx;
      paramInts[1] = ny;
      paramFloats[2] = U;
      paramFloats[3] = omegaEven[0];
      paramFloats[4] = omegaOdd[0];
      paramFloats[5] = MODES[field];
      paramFloats[6] = config.n;
      paramFloats[8] = dampingCells;
      paramFloats[9] = thicker;
      device.queue.writeBuffer(paramsBuffer, 0, params);
    }
    writeParams("swirl");

    const stepPipeline = device.createComputePipeline({
      layout: "auto",
      compute: { module: stepModule, entryPoint: "step" },
    });
    const reducePipeline = device.createComputePipeline({
      layout: "auto",
      compute: { module: reduceModule, entryPoint: "reduce" },
    });
    const stepBindings = (from: GPUBuffer, to: GPUBuffer) => device.createBindGroup({
      layout: stepPipeline.getBindGroupLayout(0),
      entries: [
        { binding: 0, resource: { buffer: paramsBuffer } },
        { binding: 1, resource: { buffer: from } },
        { binding: 2, resource: { buffer: to } },
        { binding: 3, resource: { buffer: solidBuffer } },
        { binding: 4, resource: { buffer: forceBuffer } },
      ],
    });
    const stepAToB = stepBindings(stateA, stateB), stepBToA = stepBindings(stateB, stateA);
    const reduceBindings = device.createBindGroup({
      layout: reducePipeline.getBindGroupLayout(0),
      entries: [
        { binding: 0, resource: { buffer: paramsBuffer } },
        { binding: 1, resource: { buffer: forceBuffer } },
        { binding: 2, resource: { buffer: rowsBuffer } },
      ],
    });

    const averagePipeline = device.createComputePipeline({
      layout: "auto",
      compute: { module: averageModule, entryPoint: "average" },
    });
    const referencePipeline = device.createComputePipeline({
      layout: "auto",
      compute: { module: averageModule, entryPoint: "columns" },
    });
    const averageBindings = device.createBindGroup({
      layout: averagePipeline.getBindGroupLayout(0),
      entries: [
        { binding: 0, resource: { buffer: averageBuffer } },
        { binding: 1, resource: { buffer: stateA } },
        { binding: 2, resource: { buffer: meanBuffer } },
        { binding: 3, resource: { buffer: solidBuffer } },
      ],
    });
    const referenceBindings = device.createBindGroup({
      layout: referencePipeline.getBindGroupLayout(0),
      entries: [
        { binding: 0, resource: { buffer: averageBuffer } },
        { binding: 2, resource: { buffer: meanBuffer } },
        { binding: 4, resource: { buffer: referenceBuffer } },
      ],
    });
    function encodeReference(encoder: GPUCommandEncoder): void {
      const pass = encoder.beginComputePass();
      pass.setPipeline(referencePipeline);
      pass.setBindGroup(0, referenceBindings);
      pass.dispatchWorkgroups(Math.ceil(nx / 64));
      pass.end();
    }

    const viewPipeline = device.createRenderPipeline({
      layout: "auto",
      vertex: { module: viewModule, entryPoint: "vs" },
      fragment: { module: viewModule, entryPoint: "fs", targets: [{ format }] },
    });
    const viewBindings = device.createBindGroup({
      layout: viewPipeline.getBindGroupLayout(0),
      entries: [
        { binding: 0, resource: { buffer: paramsBuffer } },
        { binding: 1, resource: { buffer: stateA } },
        { binding: 2, resource: { buffer: solidBuffer } },
        { binding: 3, resource: { buffer: meanBuffer } },
        { binding: 4, resource: { buffer: referenceBuffer } },
      ],
    });

    const validationError = await device.popErrorScope();
    const oomError = await device.popErrorScope();
    if (validationError || oomError) {
      const reason = validationError?.message ?? oomError?.message ?? "pipeline validation error";
      throw new Error(`WebGPU pipeline setup failed: ${reason}`);
    }

    // What the shaders read per cell: bit 0 says solid, bits 1 to 8 are the links that end at a wall.
    const solid = new Uint32Array(cells);
    const walls = new Uint16Array(cells);
    const drag = new Float64Array(blocks), lift = new Float64Array(blocks), pressureDrag = new Float64Array(blocks);
    // `run` counts restarts, so that a read-back from before a restart can be told apart and dropped.
    let queued = 0, recorded = 0, run = 0, blownUp = false, lost = false, destroyed = false;
    void device.lost.then(() => {
      if (!destroyed) lost = true;
    });

    function setShape(outline: Outline | null): void {
      if (destroyed) return;
      rasterise(config, outline, solid, (i, j) => j * nx + i);
      wallLinks(config, outline, solid, walls, (i, j) => j * nx + i);
      for (let k = 0; k < cells; k++) solid[k] |= walls[k];
      device.queue.writeBuffer(solidBuffer, 0, solid);
      reset();
    }

    // Uniform wind with a slight sideways ripple, as in cpu.ts.
    function reset(): void {
      run++;
      queued = 0;
      recorded = 0;
      blownUp = false;
      const state = new Float32Array(9 * cells);
      for (let i = 0; i < nx; i++) {
        const uy = 0.01 * U * Math.sin(4 * Math.PI * (i + 0.5) / nx);
        for (let q = 0; q < 9; q++) {
          const cu = 3 * (CX[q] * U + CY[q] * uy);
          const value = WEIGHTS[q] * (cu + 0.5 * cu * cu - 1.5 * (U * U + uy * uy));
          for (let j = 0; j < ny; j++) state[q * cells + j * nx + i] = value;
        }
      }
      device.queue.writeBuffer(stateA, 0, state);
      const encoder = device.createCommandEncoder();
      encoder.clearBuffer(forceBuffer);
      // An excess of 0 is the density 1 of the air at rest.
      encoder.clearBuffer(meanBuffer);
      device.queue.submit([encoder.finish()]);
    }

    function encodeSteps(pass: GPUComputePassEncoder, count: number): void {
      pass.setPipeline(stepPipeline);
      for (let s = 0; s < count; s++) {
        pass.setBindGroup(0, s % 2 ? stepBToA : stepAToB);
        pass.dispatchWorkgroups(Math.ceil(nx / 8), Math.ceil(ny / 8));
      }
    }

    // Queues blocks of steps. Each block ends with a row-wise force sum that is read back. Returns the steps queued.
    function measure(count: number): number {
      if (destroyed) return 0;
      const startedIn = run, before = queued;
      for (let b = 0; b < count && queued < blocks; b++) {
        const slot = queued++;
        const encoder = device.createCommandEncoder(), pass = encoder.beginComputePass();
        encodeSteps(pass, block);
        pass.setPipeline(reducePipeline);
        pass.setBindGroup(0, reduceBindings);
        pass.dispatchWorkgroups(Math.ceil(ny / 64));
        pass.end();
        const staging = device.createBuffer({ size: ROW_BYTES, usage: COPY_DST | MAP_READ });
        encoder.copyBufferToBuffer(rowsBuffer, 0, staging, 0, ROW_BYTES);
        encoder.clearBuffer(forceBuffer);
        device.queue.submit([encoder.finish()]);
        staging.mapAsync(GPUMapMode.READ).then(() => {
          try {
            if (!destroyed && startedIn === run) {
              const rows = new Float32Array(staging.getMappedRange());
              let fx = 0, fy = 0, fxp = 0;
              for (let j = 0; j < ny; j++) {
                fx += rows[4 * j];
                fy += rows[4 * j + 1];
                fxp += rows[4 * j + 2];
              }
              drag[slot] = fx / block * forceToCoefficient;
              lift[slot] = fy / block * forceToCoefficient;
              pressureDrag[slot] = fxp / block * forceToCoefficient;
              recorded = Math.max(recorded, slot + 1);
              if (!Number.isFinite(drag[slot]) || !Number.isFinite(lift[slot]) || !Number.isFinite(pressureDrag[slot])) {
                blownUp = true;
              }
            }
            staging.unmap();
          } finally {
            staging.destroy();
          }
        }, () => {
          // The mapping is refused when the device is lost or torn down; always release the staging handle.
          try {
            staging.destroy();
          } catch {
            // Ignore destroy errors on lost device.
          }
        });
      }
      return (queued - before) * block;
    }

    // Keeps the flow moving without recording forces, once the measurement is over. Returns the steps queued.
    function drift(count: number): number {
      if (destroyed) return 0;
      const even = 2 * Math.ceil(count / 2);
      const encoder = device.createCommandEncoder(), pass = encoder.beginComputePass();
      encodeSteps(pass, even);
      pass.end();
      encoder.clearBuffer(forceBuffer);
      device.queue.submit([encoder.finish()]);
      return even;
    }

    // Folds the density after this frame's steps into the running average of the pressure picture.
    function average(stepsCount: number): void {
      if (destroyed || stepsCount <= 0) return;
      new Float32Array(averageParams, 2 * WORD, 1)[0] = blendAfter(stepsCount, config);
      device.queue.writeBuffer(averageBuffer, 0, averageParams);
      const encoder = device.createCommandEncoder(), pass = encoder.beginComputePass();
      pass.setPipeline(averagePipeline);
      pass.setBindGroup(0, averageBindings);
      pass.dispatchWorkgroups(Math.ceil(nx / 8), Math.ceil(ny / 8));
      pass.end();
      device.queue.submit([encoder.finish()]);
    }

    function advanceFrame(): void {
      if (destroyed) return;
      if (recorded < blocks) {
        if (queued - recorded < PENDING_LIMIT) average(measure(BLOCKS_PER_FRAME));
      } else {
        average(drift(IDLE_STEPS_PER_FRAME));
      }
    }

    function render(field: Field): void {
      if (destroyed) return;
      writeParams(field);
      const encoder = device.createCommandEncoder();
      if (field === "pressure") encodeReference(encoder);
      const pass = encoder.beginRenderPass({
        colorAttachments: [{
          view: context.getCurrentTexture().createView(),
          loadOp: "clear",
          storeOp: "store",
          clearValue: { r: 1, g: 1, b: 1, a: 1 },
        }],
      });
      pass.setPipeline(viewPipeline);
      pass.setBindGroup(0, viewBindings);
      pass.draw(3);
      pass.end();
      device.queue.submit([encoder.finish()]);
    }

    // The probe reads the 3 x 3 cells around the one asked for: per population, one small copy for each of
    // three rows of three cells. The rows wrap at the top and the bottom; the columns are held at the ends.
    // Two words more: the cell's averaged density and its column's reference, for the pressure.
    const PROBE_CELLS = 3, POPULATION_WORDS = 9 * 3 * PROBE_CELLS, PROBE_BYTES = (POPULATION_WORDS + 2) * WORD;
    async function sample(i: number, j: number): Promise<FlowSample> {
      if (destroyed) throw new Error("The graphics tunnel was destroyed.");
      const first = Math.max(0, Math.min(nx - PROBE_CELLS, i - 1));
      const row = (dj: number) => ((j + dj) % ny + ny) % ny;
      const column = (di: number) => Math.max(0, Math.min(nx - 1, i + di));
      const staging = device.createBuffer({ size: PROBE_BYTES, usage: COPY_DST | MAP_READ });
      const encoder = device.createCommandEncoder();
      for (let q = 0; q < 9; q++) {
        for (let r = 0; r < 3; r++) {
          const from = (q * cells + row(r - 1) * nx + first) * WORD;
          encoder.copyBufferToBuffer(stateA, from, staging, (q * 3 + r) * PROBE_CELLS * WORD, PROBE_CELLS * WORD);
        }
      }
      encodeReference(encoder);
      encoder.copyBufferToBuffer(meanBuffer, (j * nx + i) * WORD, staging, POPULATION_WORDS * WORD, WORD);
      encoder.copyBufferToBuffer(referenceBuffer, i * WORD, staging, (POPULATION_WORDS + 1) * WORD, WORD);
      device.queue.submit([encoder.finish()]);
      const startedIn = run;
      try {
        await staging.mapAsync(GPUMapMode.READ);
        // A new shape meanwhile: these cells belong to the old flow and the old body. The next read is near.
        if (destroyed || startedIn !== run) throw new Error("The shape changed during the read.");
        const values = new Float32Array(staging.getMappedRange()).slice();
        staging.unmap();
        const isSolid = (di: number, dj: number) => (solid[row(dj) * nx + column(di)] & 1) === 1;
        const cp = isSolid(0, 0) ? 0 : pressureCoefficient(values[POPULATION_WORDS], values[POPULATION_WORDS + 1], config);
        return sampleFlow((q, di, dj) => values[(q * 3 + dj + 1) * PROBE_CELLS + column(di) - first], isSolid, true, cp, config);
      } finally {
        staging.destroy();
      }
    }

    function destroy(): void {
      if (destroyed) return;
      destroyed = true;
      run++;
      cleanup();
    }

    const score = (): Score | null => scoreRun(drag, lift, recorded, blocks, pressureDrag);
    const health = (): Health => (lost ? "lost" : blownUp ? "unstable" : "ok");

    setShape(null);

    return {
      steps, stepsPerSample: block, dragSamples: drag,
      setShape, advanceFrame, score, health, render, sample, destroy,
      time: () => recorded * block,
    };
  } catch (error) {
    cleanup();
    throw error;
  }
}
