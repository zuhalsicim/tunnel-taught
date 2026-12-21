// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Draws the flow with one triangle that covers the canvas: swirl, speed or pressure, the body on top.
struct Params { nx: u32, ny: u32, u: f32, omP: f32, omM: f32, mode: f32, cells: f32, p2: f32, damping: f32, thicker: f32 };
@group(0) @binding(0) var<uniform> P: Params;
@group(0) @binding(1) var<storage, read> src: array<f32>;
@group(0) @binding(2) var<storage, read> solid: array<u32>;
@group(0) @binding(3) var<storage, read> mean: array<f32>;     // averaged density excess per cell (average.wgsl)
@group(0) @binding(4) var<storage, read> edgeMean: array<f32>;   // its mean over the edge rows, per column

struct V { @builtin(position) pos: vec4<f32>, @location(0) uv: vec2<f32> };
@vertex fn vs(@builtin(vertex_index) i: u32) -> V {
  let p = vec2<f32>(f32((i << 1u) & 2u), f32(i & 2u));
  return V(vec4<f32>(p * 2.0 - 1.0, 0.0, 1.0), p);
}
fn vel(ci: i32, cj: i32) -> vec3<f32> {                   // velocity of one cell, z = 1 inside the body
  let nx = i32(P.nx); let ny = i32(P.ny);
  let i = clamp(ci, 0, nx - 1); let j = ((cj % ny) + ny) % ny;
  let k = u32(j * nx + i); let n = P.nx * P.ny;
  if ((solid[k] & 1u) != 0u) { return vec3<f32>(0.0, 0.0, 1.0); }
  let a1 = src[n + k]; let a2 = src[2u * n + k]; let a3 = src[3u * n + k]; let a4 = src[4u * n + k];
  let a5 = src[5u * n + k]; let a6 = src[6u * n + k]; let a7 = src[7u * n + k]; let a8 = src[8u * n + k];
  let rho = 1.0 + src[k] + a1 + a2 + a3 + a4 + a5 + a6 + a7 + a8;
  return vec3<f32>((a1 - a3 + a5 - a6 - a7 + a8) / rho, (a2 - a4 + a5 + a6 - a7 - a8) / rho, 0.0);
}
fn pressure(ci: i32, cj: i32) -> f32 {                   // pressure coefficient of one cell, 0 inside the body (probe.ts)
  let nx = i32(P.nx); let ny = i32(P.ny);
  let i = clamp(ci, 0, nx - 1); let j = ((cj % ny) + ny) % ny;
  let k = u32(j * nx + i);
  if ((solid[k] & 1u) != 0u) { return 0.0; }
  return (mean[k] - edgeMean[i]) / 3.0 / (0.5 * P.u * P.u);
}
fn spin(i: i32, j: i32) -> f32 {                           // vorticity in units of wind speed per cargo diameter
  return ((vel(i + 1, j).y - vel(i - 1, j).y) - (vel(i, j + 1).x - vel(i, j - 1).x)) * 0.5 * P.cells / P.u;
}
@fragment fn fs(v: V) -> @location(0) vec4<f32> {
  let g = vec2<f32>(v.uv.x * f32(P.nx), v.uv.y * f32(P.ny)) - 0.5;
  let b = floor(g); let t = g - b; let i = i32(b.x); let j = i32(b.y);
  let paper = vec3<f32>(0.980, 0.973, 0.961);
  let body = mix(mix(vel(i, j).z, vel(i + 1, j).z, t.x), mix(vel(i, j + 1).z, vel(i + 1, j + 1).z, t.x), t.y);
  var c = paper;
  let cold = vec3<f32>(0.122, 0.306, 0.612); let warm = vec3<f32>(0.706, 0.220, 0.043);
  if (P.mode > 1.5) {
    // Averaged pressure against the tunnel's edge: high warm, low cold.
    let cp = mix(mix(pressure(i, j), pressure(i + 1, j), t.x), mix(pressure(i, j + 1), pressure(i + 1, j + 1), t.x), t.y);
    let a = pow(max(0.0, (min(abs(cp), 1.0) - 0.03) / 0.97), 0.7);
    c = mix(paper, select(cold, warm, cp > 0.0), a);
  } else if (P.mode > 0.5) {
    let s = mix(mix(length(vel(i, j).xy), length(vel(i + 1, j).xy), t.x), mix(length(vel(i, j + 1).xy), length(vel(i + 1, j + 1).xy), t.x), t.y);
    c = mix(paper, vec3<f32>(0.137, 0.306, 0.608), clamp(s / P.u / 1.6, 0.0, 1.0));
  } else {
    var w = mix(mix(spin(i, j), spin(i + 1, j), t.x), mix(spin(i, j + 1), spin(i + 1, j + 1), t.x), t.y) / 3.0;
    w *= smoothstep(1.0, 4.0, g.x) * smoothstep(1.0, 8.0, f32(P.nx) - 1.0 - g.x);   // inlet and outlet columns are boundary values, not flow
    let a = pow(max(0.0, (min(abs(w), 1.0) - 0.06) / 0.94), 0.7);
    c = mix(paper, select(cold, warm, w > 0.0), a);
  }
  return vec4<f32>(mix(c, vec3<f32>(0.078, 0.086, 0.098), smoothstep(0.35, 0.65, body)), 1.0);
}
