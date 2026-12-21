// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// The pressure picture's two passes (see probe.ts): fold the density of now into a running average, and
// take the mean of that average over the edge rows, column by column. Densities are kept as their excess over 1.
struct Average { nx: u32, ny: u32, blend: f32, edge: u32 };
@group(0) @binding(0) var<uniform> A: Average;
@group(0) @binding(1) var<storage, read> src: array<f32>;
@group(0) @binding(2) var<storage, read_write> mean: array<f32>;
@group(0) @binding(3) var<storage, read> solid: array<u32>;
@group(0) @binding(4) var<storage, read_write> edgeMean: array<f32>;

@compute @workgroup_size(8, 8) fn average(@builtin(global_invocation_id) id: vec3<u32>) {
  if (id.x >= A.nx || id.y >= A.ny) { return; }
  let n = A.nx * A.ny; let k = id.y * A.nx + id.x;
  if ((solid[k] & 1u) != 0u) { return; }
  var e = 0.0;
  for (var q = 0u; q < 9u; q++) { e += src[q * n + k]; }
  mean[k] += A.blend * (e - mean[k]);
}

// One thread per column; no body reaches the edge rows.
@compute @workgroup_size(64) fn columns(@builtin(global_invocation_id) id: vec3<u32>) {
  let i = id.x;
  if (i >= A.nx) { return; }
  var sum = 0.0;
  for (var e = 0u; e < A.edge; e++) { sum += mean[e * A.nx + i] + mean[(A.ny - 1u - e) * A.nx + i]; }
  edgeMean[i] = sum / f32(2u * A.edge);
}
