// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// One tunnel step for every cell: stream, boundary rules, collide (pull scheme, two buffers).
// Populations are stored as the difference to the rest state (f - w), which keeps single
// precision accurate at low speed. Each cell adds the force it hands to the body to `force`.
struct Params { nx: u32, ny: u32, u: f32, omP: f32, omM: f32, p0: f32, p1: f32, p2: f32, damping: f32, thicker: f32 };
@group(0) @binding(0) var<uniform> P: Params;
@group(0) @binding(1) var<storage, read> src: array<f32>;
@group(0) @binding(2) var<storage, read_write> dst: array<f32>;
@group(0) @binding(3) var<storage, read> solid: array<u32>;   // bit 0: solid cell; bit d: a wall ends link d
@group(0) @binding(4) var<storage, read_write> force: array<vec4<f32>>;

const CX = array<i32, 9>(0, 1, 0, -1, 0, 1, -1, -1, 1);
const CY = array<i32, 9>(0, 0, 1, 0, -1, 1, 1, -1, -1);
const OPP = array<u32, 9>(0u, 3u, 4u, 1u, 2u, 7u, 8u, 5u, 6u);
const W0 = 4.0 / 9.0; const W1 = 1.0 / 9.0; const W5 = 1.0 / 36.0;
const WEIGHTS = array<f32, 9>(W0, W1, W1, W1, W1, W5, W5, W5, W5);

@compute @workgroup_size(8, 8)
fn step(@builtin(global_invocation_id) id: vec3<u32>) {
  let nx = P.nx; let ny = P.ny;
  if (id.x >= nx || id.y >= ny) { return; }
  let k = id.y * nx + id.x;
  let cell = solid[k];
  if ((cell & 1u) != 0u) { return; }
  let n = nx * ny;
  let i = i32(id.x); let j = i32(id.y);
  var h: array<f32, 9>;
  var f = vec4<f32>(0.0);
  var srcDrho = 0.0;
  if ((cell & 0x1FEu) != 0u) {
    srcDrho = src[k] + src[n + k] + src[2u * n + k] + src[3u * n + k] + src[4u * n + k]
      + src[5u * n + k] + src[6u * n + k] + src[7u * n + k] + src[8u * n + k];
  }
  h[0] = src[k];
  for (var q = 1u; q < 9u; q++) {
    let si = i - CX[q];
    let sj = (j - CY[q] + i32(ny)) % i32(ny);
    if (si < 0 || si >= i32(nx)) { h[q] = 0.0; continue; }          // set by the inlet or outlet rule below
    let o = OPP[q];
    if (((cell >> o) & 1u) != 0u) {                                    // wall: the population comes back
      let v = src[o * n + k];
      h[q] = v;
      let cxo = f32(CX[o]);
      f += vec4<f32>(2.0 * v * cxo, 2.0 * v * f32(CY[o]), 2.0 * WEIGHTS[o] * srcDrho * cxo, 0.0);
    } else {
      h[q] = src[q * n + u32(sj) * nx + u32(si)];
    }
  }
  let U = P.u;
  if (id.x == 0u) {                                                    // inlet: fixed velocity (Zou and He)
    let rho = (1.0 + h[0] + h[2] + h[4] + 2.0 * (h[3] + h[6] + h[7])) / (1.0 - U);
    h[1] = h[3] + (2.0 / 3.0) * rho * U;
    h[5] = h[7] - 0.5 * (h[2] - h[4]) + rho * U / 6.0;
    h[8] = h[6] + 0.5 * (h[2] - h[4]) + rho * U / 6.0;
  }
  if (id.x == nx - 1u) {                                               // outlet: fixed pressure
    let uo = h[0] + h[2] + h[4] + 2.0 * (h[1] + h[5] + h[8]);
    h[3] = h[1] - (2.0 / 3.0) * uo;
    h[7] = h[5] + 0.5 * (h[2] - h[4]) - uo / 6.0;
    h[6] = h[8] - 0.5 * (h[2] - h[4]) - uo / 6.0;
  }
  let drho = h[0] + h[1] + h[2] + h[3] + h[4] + h[5] + h[6] + h[7] + h[8];
  let rho = 1.0 + drho;
  let ux = (h[1] - h[3] + h[5] - h[6] - h[7] + h[8]) / rho;
  let uy = (h[2] - h[4] + h[5] + h[6] - h[7] - h[8]) / rho;
  let usq = 1.5 * (ux * ux + uy * uy);
  // Over the last cells before the outlet the air thickens with the square of the way in (`latticeOf`).
  var omP = P.omP; var omM = P.omM;
  if (P.damping > 0.0) {
    let wayIn = (f32(id.x) + 0.5 - f32(nx)) / P.damping + 1.0;
    if (wayIn > 0.0) {
      let tauP = 0.5 + (1.0 / P.omP - 0.5) * (1.0 + P.thicker * wayIn * wayIn);
      omP = 1.0 / tauP;
      omM = 1.0 / (0.5 + 0.1875 / (tauP - 0.5));
    }
  }
  dst[k] = h[0] - omP * (h[0] - W0 * (drho - rho * usq));
  // two relaxation times: even and odd parts of each opposite pair relax at different rates
  var cu = 3.0 * ux;
  var dp = omP * (0.5 * (h[1] + h[3]) - W1 * (drho + rho * (0.5 * cu * cu - usq)));
  var dm = omM * (0.5 * (h[1] - h[3]) - W1 * rho * cu);
  dst[n + k] = h[1] - dp - dm; dst[3u * n + k] = h[3] - dp + dm;
  cu = 3.0 * uy;
  dp = omP * (0.5 * (h[2] + h[4]) - W1 * (drho + rho * (0.5 * cu * cu - usq)));
  dm = omM * (0.5 * (h[2] - h[4]) - W1 * rho * cu);
  dst[2u * n + k] = h[2] - dp - dm; dst[4u * n + k] = h[4] - dp + dm;
  cu = 3.0 * (ux + uy);
  dp = omP * (0.5 * (h[5] + h[7]) - W5 * (drho + rho * (0.5 * cu * cu - usq)));
  dm = omM * (0.5 * (h[5] - h[7]) - W5 * rho * cu);
  dst[5u * n + k] = h[5] - dp - dm; dst[7u * n + k] = h[7] - dp + dm;
  cu = 3.0 * (uy - ux);
  dp = omP * (0.5 * (h[6] + h[8]) - W5 * (drho + rho * (0.5 * cu * cu - usq)));
  dm = omM * (0.5 * (h[6] - h[8]) - W5 * rho * cu);
  dst[6u * n + k] = h[6] - dp - dm; dst[8u * n + k] = h[8] - dp + dm;
  force[k] += f;
}
