// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { afterEach, describe, expect, it } from "vitest";
import { attachPen } from "../src/draw.ts";
import { TUNNEL } from "../src/tunnel/config.ts";
import { makeGpuTunnel } from "../src/tunnel/gpu.ts";
import type { Point } from "../src/tunnel/types.ts";
import { makeProjection } from "../src/view.ts";

interface MockGpuHarness {
  destroyedBuffers: number;
  createdBuffers: number;
  deviceDestroyed: boolean;
  contextUnconfigured: boolean;
  install(): void;
  canvas: HTMLCanvasElement;
}

function makeMockGpu(options: {
  wgslErrorIn?: string;
  pipelineValidationError?: string;
} = {}): MockGpuHarness {
  const g = globalThis as Record<string, unknown>;
  g.GPUBufferUsage = {
    MAP_READ: 1,
    MAP_WRITE: 2,
    COPY_SRC: 4,
    COPY_DST: 8,
    INDEX: 16,
    VERTEX: 32,
    UNIFORM: 64,
    STORAGE: 128,
  };
  g.GPUMapMode = { READ: 1, WRITE: 2 };

  const harness: MockGpuHarness = {
    destroyedBuffers: 0,
    createdBuffers: 0,
    deviceDestroyed: false,
    contextUnconfigured: false,
    canvas: {} as HTMLCanvasElement,
    install() {},
  };

  const scopeStack: (GPUError | null)[] = [];
  let pendingPipelineError = options.pipelineValidationError ?? null;

  const mockContext = {
    configure() {},
    unconfigure() {
      harness.contextUnconfigured = true;
    },
    getCurrentTexture() {
      return { createView: () => ({}) };
    },
  };

  harness.canvas = {
    width: 240,
    height: 120,
    getContext(kind: string) {
      return kind === "webgpu" ? mockContext : null;
    },
  } as unknown as HTMLCanvasElement;

  const mockDevice = {
    lost: new Promise<GPUDeviceLostInfo>(() => {}),
    queue: {
      writeBuffer() {},
      submit() {},
    },
    pushErrorScope() {
      scopeStack.push(null);
    },
    async popErrorScope() {
      return scopeStack.pop() ?? null;
    },
    createShaderModule(desc: { label?: string; code: string }) {
      const fail = options.wgslErrorIn && desc.label === options.wgslErrorIn;
      return {
        async getCompilationInfo() {
          return {
            messages: fail
              ? [{ type: "error", lineNum: 7, linePos: 1, offset: 0, length: 4, message: "synthetic WGSL syntax error" }]
              : [],
          };
        },
      };
    },
    createBuffer(desc: { size: number }) {
      harness.createdBuffers++;
      const backing = new ArrayBuffer(desc.size);
      return {
        async mapAsync() {},
        getMappedRange: () => backing,
        unmap() {},
        destroy() {
          harness.destroyedBuffers++;
        },
      };
    },
    createComputePipeline() {
      if (pendingPipelineError && scopeStack.length > 0) {
        scopeStack[scopeStack.length - 1] = { message: pendingPipelineError } as GPUError;
        pendingPipelineError = null;
      }
      return { getBindGroupLayout: () => ({}) };
    },
    createRenderPipeline() {
      return { getBindGroupLayout: () => ({}) };
    },
    createBindGroup() {
      return {};
    },
    createCommandEncoder() {
      const pass = {
        setPipeline() {},
        setBindGroup() {},
        dispatchWorkgroups() {},
        draw() {},
        end() {},
      };
      return {
        beginComputePass: () => pass,
        beginRenderPass: () => pass,
        clearBuffer() {},
        copyBufferToBuffer() {},
        finish: () => ({}),
      };
    },
    destroy() {
      harness.deviceDestroyed = true;
    },
  };

  harness.install = () => {
    Object.defineProperty(globalThis, "navigator", {
      configurable: true,
      value: {
        gpu: {
          getPreferredCanvasFormat: () => "bgra8unorm",
          requestAdapter: async () => ({
            requestDevice: async () => mockDevice,
          }),
        },
      },
    });
  };
  return harness;
}

const originalNavigator = globalThis.navigator;
afterEach(() => {
  Object.defineProperty(globalThis, "navigator", {
    configurable: true,
    value: originalNavigator,
  });
});

describe("WebGPU shader compilation and validation safety", () => {
  it("compiles all four WGSL modules with error scopes and cleans up all GPU resources on destroy()", async () => {
    const mock = makeMockGpu();
    mock.install();
    const tunnel = await makeGpuTunnel(TUNNEL, mock.canvas);
    expect(tunnel).not.toBeNull();
    expect(tunnel!.health()).toBe("ok");
    expect(mock.createdBuffers).toBe(9);
    expect(mock.deviceDestroyed).toBe(false);

    tunnel!.destroy();
    expect(mock.destroyedBuffers).toBe(9);
    expect(mock.contextUnconfigured).toBe(true);
    expect(mock.deviceDestroyed).toBe(true);
  });

  it("rejects broken WGSL via getCompilationInfo(), destroys the device, and returns null for CPU fallback", async () => {
    const mock = makeMockGpu({ wgslErrorIn: "reduce.wgsl" });
    mock.install();
    const tunnel = await makeGpuTunnel(TUNNEL, mock.canvas);
    expect(tunnel).toBeNull();
    expect(mock.deviceDestroyed).toBe(true);
  });

  it("catches async WebGPU pipeline validation errors via popErrorScope() and frees all allocated buffers", async () => {
    const mock = makeMockGpu({ pipelineValidationError: "bind group layout mismatch" });
    mock.install();
    const tunnel = await makeGpuTunnel(TUNNEL, mock.canvas);
    expect(tunnel).toBeNull();
    expect(mock.createdBuffers).toBe(9);
    expect(mock.destroyedBuffers).toBe(9);
    expect(mock.contextUnconfigured).toBe(true);
    expect(mock.deviceDestroyed).toBe(true);
  });
});

describe("touch drawing cancellation and degenerate swipe protection", () => {
  function makeMockCanvas() {
    const listeners = new Map<string, ((ev: PointerEvent) => void)[]>();
    const canvas = {
      width: 1200,
      height: 600,
      getBoundingClientRect: () => ({ left: 0, top: 0, width: 1200, height: 600 }),
      setPointerCapture() {},
      hasPointerCapture: () => true,
      releasePointerCapture() {},
      addEventListener(type: string, cb: (ev: PointerEvent) => void) {
        listeners.set(type, [...(listeners.get(type) ?? []), cb]);
      },
      emit(type: string, clientX: number, clientY: number, pointerId = 1) {
        const ev = { clientX, clientY, pointerId, pointerType: "touch" } as PointerEvent;
        for (const cb of listeners.get(type) ?? []) cb(ev);
      },
    };
    return canvas;
  }

  it("clears stuck drawing state on lostpointercapture and pointercancel without committing partial strokes", () => {
    const mockCanvas = makeMockCanvas();
    const committed: Point[][] = [];
    const projection = makeProjection(mockCanvas as unknown as HTMLCanvasElement, TUNNEL);
    const pen = attachPen(
      mockCanvas as unknown as HTMLCanvasElement,
      projection,
      TUNNEL,
      outline => committed.push(outline),
      () => false,
    );

    // Start a 12-point touch loop, then lose pointer capture (OS gesture / interrupted touch).
    mockCanvas.emit("pointerdown", 240, 240, 7);
    for (let k = 1; k <= 12; k++) {
      const angle = (2 * Math.PI * k) / 12;
      mockCanvas.emit("pointermove", 300 + 80 * Math.cos(angle), 300 + 60 * Math.sin(angle), 7);
    }
    expect(pen.stroke()).not.toBeNull();
    mockCanvas.emit("lostpointercapture", 300, 240, 7);
    expect(pen.stroke()).toBeNull();
    expect(committed).toHaveLength(0);

    // Next normal touch loop succeeds cleanly (drawing is never left stuck).
    mockCanvas.emit("pointerdown", 380, 300, 8);
    for (let k = 1; k <= 12; k++) {
      const angle = (2 * Math.PI * k) / 12;
      mockCanvas.emit("pointermove", 300 + 80 * Math.cos(angle), 300 + 60 * Math.sin(angle), 8);
    }
    mockCanvas.emit("pointerup", 380, 300, 8);
    expect(pen.stroke()).toBeNull();
    expect(committed).toHaveLength(1);
    expect(committed[0]).toHaveLength(TUNNEL.maxVertices);
  });

  it("ignores accidental straight-line swipes that would close into an illegal zero-thickness plate", () => {
    const mockCanvas = makeMockCanvas();
    const committed: Point[][] = [];
    const projection = makeProjection(mockCanvas as unknown as HTMLCanvasElement, TUNNEL);
    attachPen(
      mockCanvas as unknown as HTMLCanvasElement,
      projection,
      TUNNEL,
      outline => committed.push(outline),
      () => false,
    );

    mockCanvas.emit("pointerdown", 200, 300, 1);
    for (let step = 1; step <= 12; step++) {
      mockCanvas.emit("pointermove", 200 + step * 20, 300, 1);
    }
    mockCanvas.emit("pointerup", 440, 300, 1);
    expect(committed).toHaveLength(0);
  });
});
