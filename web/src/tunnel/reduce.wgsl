// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Sums the force along each grid row, so that one small buffer is read back per block of
// steps instead of the whole grid.
struct Params { nx: u32, ny: u32, u: f32, omP: f32, omM: f32, p0: f32, p1: f32, p2: f32, damping: f32, thicker: f32 };
@group(0) @binding(0) var<uniform> P: Params;
@group(0) @binding(1) var<storage, read> force: array<vec4<f32>>;
@group(0) @binding(2) var<storage, read_write> rows: array<vec4<f32>>;
@compute @workgroup_size(64)
fn reduce(@builtin(global_invocation_id) id: vec3<u32>) {
  if (id.x >= P.ny) { return; }
  var s = vec4<f32>(0.0);
  for (var i = 0u; i < P.nx; i++) { s += force[id.x * P.nx + i]; }
  rows[id.x] = s;
}
