// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { isInside } from "./tunnel/lattice.ts";
import type { Outline } from "./tunnel/types.ts";

/**
 * The drag guesser of the school (school/train_guesser.py): a small picture model that tells the practice
 * drag of an outline before the tunnel has run. It is written out here in plain code, so the page needs no
 * library for it, and a test holds its guesses against the ones the trained model gives in Python.
 */

/** The build box of the standard tunnel, drawn with PIXELS per cargo diameter (src/tunnel_taught/school.py). */
export const PICTURE = { xMin: -3, xMax: 9, yMin: -2, yMax: 2, pixels: 16 } as const;
export const COLUMNS = (PICTURE.xMax - PICTURE.xMin) * PICTURE.pixels;
export const ROWS = (PICTURE.yMax - PICTURE.yMin) * PICTURE.pixels;
/** Channels of the five blocks and width of the hidden layer: the shape of the weights in guesser.bin. */
const CHANNELS = [8, 16, 32, 32, 32];
const HIDDEN = 32;

/** 1 where a pixel's centre lies in the outline or the cargo, rows from the top. */
export function picture(outline: Outline | null): Float32Array {
  const out = new Float32Array(ROWS * COLUMNS);
  const vertices = outline !== null && outline.length >= 3 ? outline : null;
  for (let row = 0; row < ROWS; row++) {
    const y = PICTURE.yMax - (row + 0.5) / PICTURE.pixels;
    for (let column = 0; column < COLUMNS; column++) {
      const x = PICTURE.xMin + (column + 0.5) / PICTURE.pixels;
      const inCargo = x * x + y * y < 0.25;
      out[row * COLUMNS + column] = inCargo || (vertices !== null && isInside(vertices, x, y)) ? 1 : 0;
    }
  }
  return out;
}

interface Layer {
  weight: Float32Array;
  bias: Float32Array;
}

export interface Guesser {
  convolutions: Layer[];
  hidden: Layer;
  output: Layer;
  mean: number;
  scale: number;
}

/** Reads the numbers of guesser.bin in the order school/train_guesser.py wrote them. */
export function readGuesser(numbers: Float32Array): Guesser {
  let at = 0;
  const take = (count: number) => {
    if (at + count > numbers.length) throw new Error("guesser.bin is shorter than the model it should hold.");
    const part = numbers.subarray(at, at + count);
    at += count;
    return part;
  };
  const convolutions: Layer[] = [];
  let before = 1;
  for (const after of CHANNELS) {
    convolutions.push({ weight: take(after * before * 9), bias: take(after) });
    before = after;
  }
  const flat = before * (ROWS >> CHANNELS.length) * (COLUMNS >> CHANNELS.length);
  const hidden = { weight: take(HIDDEN * flat), bias: take(HIDDEN) };
  const output = { weight: take(HIDDEN), bias: take(1) };
  const [mean, scale] = take(2);
  if (at !== numbers.length) throw new Error("guesser.bin holds more numbers than the model has.");
  return { convolutions, hidden, output, mean, scale };
}

/** 3 x 3 convolution with zero padding, then ReLU, then 2 x 2 max pooling. Channels first. */
function block(input: Float32Array, channels: number, height: number, width: number, layer: Layer): Float32Array {
  const out = layer.bias.length;
  const convolved = new Float32Array(out * height * width);
  for (let o = 0; o < out; o++) {
    const plane = convolved.subarray(o * height * width, (o + 1) * height * width);
    plane.fill(layer.bias[o]);
    for (let c = 0; c < channels; c++) {
      const source = input.subarray(c * height * width, (c + 1) * height * width);
      for (let dy = -1; dy <= 1; dy++) {
        for (let dx = -1; dx <= 1; dx++) {
          const w = layer.weight[((o * channels + c) * 3 + dy + 1) * 3 + dx + 1];
          if (w === 0) continue;
          for (let y = Math.max(0, -dy); y < Math.min(height, height - dy); y++) {
            const row = y * width, from = (y + dy) * width + dx;
            for (let x = Math.max(0, -dx); x < Math.min(width, width - dx); x++) plane[row + x] += w * source[from + x];
          }
        }
      }
    }
  }
  const h = height >> 1, w = width >> 1;
  const pooled = new Float32Array(out * h * w);
  for (let o = 0; o < out; o++) {
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const at = o * height * width + 2 * y * width + 2 * x;
        const top = Math.max(convolved[at], convolved[at + 1]);
        const bottom = Math.max(convolved[at + width], convolved[at + width + 1]);
        pooled[(o * h + y) * w + x] = Math.max(top, bottom, 0); // ReLU before pooling equals ReLU after it
      }
    }
  }
  return pooled;
}

/** The guessed practice drag of the body in the picture. */
export function guess(model: Guesser, image: Float32Array): number {
  let data = image, channels = 1, height = ROWS, width = COLUMNS;
  for (const layer of model.convolutions) {
    data = block(data, channels, height, width, layer);
    channels = layer.bias.length;
    height >>= 1;
    width >>= 1;
  }
  let sum = model.output.bias[0];
  for (let k = 0; k < HIDDEN; k++) {
    let unit = model.hidden.bias[k];
    for (let i = 0; i < data.length; i++) unit += model.hidden.weight[k * data.length + i] * data[i];
    sum += model.output.weight[k] * Math.max(unit, 0);
  }
  return Math.exp(sum * model.scale + model.mean);
}
