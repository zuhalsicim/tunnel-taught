// The same tunnel as cpu.ts, as a WebGPU compute program in single precision.
// One GPU step is "stream, boundary rules, collide" in a single pass (step.wgsl). Forces are summed
// per row on the GPU (reduce.wgsl) and read back once per block of steps, so the drag is known
// per block, not per step.
import { latticeOf, rasterise, wallLinks } from "./lattice.ts";
import reduceShader from "./reduce.wgsl?raw";
import { scoreRun } from "./score.ts";
import stepShader from "./step.wgsl?raw";
import type { Health, Outline, Score, Tunnel, TunnelConfig } from "./types.ts";
import viewShader from "./view.wgsl?raw";

export interface GpuTunnel extends Tunnel {
  /** Draws the flow on the canvas: the speed, or else the spin of the fluid. */
  render(showSpeed: boolean): void;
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

/** Resolves to null when the browser or the machine has no WebGPU. */
export async function makeGpuTunnel(config: TunnelConfig, canvas: HTMLCanvasElement): Promise<GpuTunnel | null> {
  if (!navigator.gpu) return null;
  const adapter = await navigator.gpu.requestAdapter({ powerPreference: "high-performance" });
  const context = canvas.getContext("webgpu");
  if (!adapter || !context) return null;
  const device = await adapter.requestDevice();
  const format = navigator.gpu.getPreferredCanvasFormat();
  context.configure({ device, format, alphaMode: "opaque" });
  return buildTunnel(config, device, context, format);
}

function buildTunnel(
  config: TunnelConfig,
  device: GPUDevice,
  context: GPUCanvasContext,
  format: GPUTextureFormat,
): GpuTunnel {
  const { nx, ny, omegaEven, omegaOdd, dampingCells, thicker, forceToCoefficient } = latticeOf(config);
  const cells = nx * ny, U = config.u;
  // Steps per force read-back. Even, so that every block ends with the state back in the first buffer.
  const block = Math.max(8, 2 * Math.round(config.n * 4 / 3));
  const blocks = Math.ceil(config.flowThroughs * nx / U / block), steps = blocks * block;

  const { STORAGE, UNIFORM, COPY_SRC, COPY_DST, MAP_READ } = GPUBufferUsage;
  const WORD = 4;   // bytes in an f32 or u32
  const ROW_BYTES = 2 * WORD * ny;
  const stateA = device.createBuffer({ size: 9 * WORD * cells, usage: STORAGE | COPY_DST });
  const stateB = device.createBuffer({ size: 9 * WORD * cells, usage: STORAGE | COPY_DST });
  const solidBuffer = device.createBuffer({ size: WORD * cells, usage: STORAGE | COPY_DST });
  const forceBuffer = device.createBuffer({ size: 2 * WORD * cells, usage: STORAGE | COPY_DST });
  const rowsBuffer = device.createBuffer({ size: ROW_BYTES, usage: STORAGE | COPY_SRC });
  const paramsBuffer = device.createBuffer({ size: 40, usage: UNIFORM | COPY_DST });

  // The `Params` struct of the shaders: the grid size as two integers, then as floats the wind
  // speed, the two relaxation rates at the inlet, the view mode (1 for speed), the cells per cargo
  // diameter, an unused word, the cells of the damping stretch and how much thicker the air gets there.
  const params = new ArrayBuffer(40);
  const paramInts = new Uint32Array(params), paramFloats = new Float32Array(params);
  function writeParams(showSpeed: boolean): void {
    paramInts[0] = nx;
    paramInts[1] = ny;
    paramFloats[2] = U;
    paramFloats[3] = omegaEven[0];
    paramFloats[4] = omegaOdd[0];
    paramFloats[5] = showSpeed ? 1 : 0;
    paramFloats[6] = config.n;
    paramFloats[8] = dampingCells;
    paramFloats[9] = thicker;
    device.queue.writeBuffer(paramsBuffer, 0, params);
  }
  writeParams(false);

  const stepPipeline = device.createComputePipeline({
    layout: "auto",
    compute: { module: device.createShaderModule({ code: stepShader }), entryPoint: "step" },
  });
  const reducePipeline = device.createComputePipeline({
    layout: "auto",
    compute: { module: device.createShaderModule({ code: reduceShader }), entryPoint: "reduce" },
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

  const viewModule = device.createShaderModule({ code: viewShader });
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
    ],
  });

  // What the shaders read per cell: bit 0 says solid, bits 1 to 8 are the links that end at a wall.
  const solid = new Uint32Array(cells);
  const walls = new Uint16Array(cells);
  const drag = new Float64Array(blocks), lift = new Float64Array(blocks);
  // `run` counts restarts, so that a read-back from before a restart can be told apart and dropped.
  let queued = 0, recorded = 0, run = 0, blownUp = false, lost = false;
  void device.lost.then(() => { lost = true; });

  function setShape(outline: Outline | null): void {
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
    device.queue.submit([encoder.finish()]);
  }

  function encodeSteps(pass: GPUComputePassEncoder, count: number): void {
    pass.setPipeline(stepPipeline);
    for (let s = 0; s < count; s++) {
      pass.setBindGroup(0, s % 2 ? stepBToA : stepAToB);
      pass.dispatchWorkgroups(Math.ceil(nx / 8), Math.ceil(ny / 8));
    }
  }

  // Queues blocks of steps. Each block ends with a row-wise force sum that is read back.
  function measure(count: number): void {
    const startedIn = run;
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
        if (startedIn === run) {
          const rows = new Float32Array(staging.getMappedRange());
          let fx = 0, fy = 0;
          for (let j = 0; j < ny; j++) {
            fx += rows[2 * j];
            fy += rows[2 * j + 1];
          }
          drag[slot] = fx / block * forceToCoefficient;
          lift[slot] = fy / block * forceToCoefficient;
          recorded = Math.max(recorded, slot + 1);
          if (!Number.isFinite(drag[slot])) blownUp = true;
        }
        staging.unmap();
        staging.destroy();
      }, () => {
        // The mapping is refused when the device is lost, and health() reports that.
      });
    }
  }

  // Keeps the flow moving without recording forces, once the measurement is over.
  function drift(count: number): void {
    const encoder = device.createCommandEncoder(), pass = encoder.beginComputePass();
    encodeSteps(pass, 2 * Math.ceil(count / 2));
    pass.end();
    encoder.clearBuffer(forceBuffer);
    device.queue.submit([encoder.finish()]);
  }

  function advanceFrame(): void {
    if (recorded < blocks) {
      if (queued - recorded < PENDING_LIMIT) measure(BLOCKS_PER_FRAME);
    } else {
      drift(IDLE_STEPS_PER_FRAME);
    }
  }

  function render(showSpeed: boolean): void {
    writeParams(showSpeed);
    const encoder = device.createCommandEncoder();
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

  const score = (): Score | null => scoreRun(drag, lift, recorded, blocks);
  const health = (): Health => (lost ? "lost" : blownUp ? "unstable" : "ok");

  setShape(null);

  return {
    steps, stepsPerSample: block, dragSamples: drag,
    setShape, advanceFrame, score, health, render,
    time: () => recorded * block,
  };
}
