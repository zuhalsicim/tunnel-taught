// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Starting shapes for the Design panel: a teardrop, an ellipse, a wedge and a family of airfoils. Each is
// drawn at a size of its own and then scaled about the cargo centre until it wraps the cargo snugly.
import { clearance, round3 } from "./edit.ts";
import type { Point } from "./tunnel/types.ts";

export type StartKind = "teardrop" | "ellipse" | "wedge" | "airfoil";

/** The three numbers of a four-digit NACA section, as fractions of the chord. */
export interface Airfoil {
  /** Greatest thickness. */
  thickness: number;
  /** Greatest height of the camber line above the chord. */
  camber: number;
  /** Where along the chord the camber line is highest. */
  camberAt: number;
}

/**
 * The ranges the sliders offer, in fractions of the chord. The thinnest is the classic NACA 0012; below 0.11
 * the section has to be so long to hold the cargo that its nose leaves the build box. The tests hold every
 * corner of these ranges.
 */
export const AIRFOIL_RANGE = {
  thickness: { min: 0.12, max: 0.6, start: 0.3 },
  camber: { min: 0, max: 0.06, start: 0 },
  camberAt: { min: 0.2, max: 0.6, start: 0.4 },
} as const;

/**
 * How far the nearest edge of a starting shape lies from the cargo centre, in cargo diameters: a hundredth
 * outside the cargo. Snug, as the best shapes on the board are, and still clear of it after the corners are
 * rounded to thousandths.
 */
export const WRAP = 0.51;

/** The shape scaled about the cargo centre so that its nearest edge lies WRAP from it, in thousandths. */
function wrap(corners: readonly Point[]): Point[] {
  const scale = WRAP / clearance(corners);
  // "+ 0" turns a rounded -0 into 0, which reads the same in a link.
  return corners.map(([x, y]): Point => [round3(scale * x) + 0, round3(scale * y) + 0]);
}

/** `count` points from a to b, a included and b not. */
function along(a: Point, b: Point, count: number): Point[] {
  return Array.from({ length: count }, (_, k): Point => {
    const t = k / count;
    return [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])];
  });
}

/**
 * A round nose around the cargo and two straight sides that meet in a point downwind: the sides are the
 * tangents from the tail's tip to the nose circle. Corners run counter-clockwise from the tip.
 */
function teardrop(): Point[] {
  const tail = 4;   // the tip's distance from the centre, in radii of the nose
  const touch = Math.acos(1 / tail);   // where a tangent from the tip touches the nose circle
  // About a sixth of a diameter apart, so that a finger can still tell two of them apart on a phone.
  const arc = 13;
  const nose = Array.from({ length: arc }, (_, k): Point => {
    const angle = touch + k * (2 * Math.PI - 2 * touch) / (arc - 1);
    return [Math.cos(angle), Math.sin(angle)];
  });
  const tip: Point = [tail, 0];
  return [...along(tip, nose[0], 4), ...nose, ...along(nose[arc - 1], tip, 4).slice(1)];
}

/** An ellipse two and a half times as long as it is high, centred on the cargo. */
function ellipse(): Point[] {
  const count = 24;
  return Array.from({ length: count }, (_, k): Point => {
    const angle = 2 * Math.PI * k / count;
    return [2.5 * Math.cos(angle), Math.sin(angle)];
  });
}

/** A point into the wind and a flat back: the shape a wind tunnel shows first because it does so badly. */
function wedge(): Point[] {
  const nose: Point = [-3, 0], top: Point = [1.2, 1.5], bottom: Point = [1.2, -1.5];
  return [...along(top, nose, 6), ...along(nose, bottom, 6), ...along(bottom, top, 4)];
}

/** Points of the chord per side, closer together at the nose and the tail, where the section curves most. */
const AIRFOIL_STATIONS = 13;

/**
 * A four-digit NACA section with a closed tail, the cargo on the camber line where the section is thickest.
 * Corners run counter-clockwise from the tail, over the top to the nose and back underneath.
 */
function airfoil({ thickness, camber, camberAt }: Airfoil): Point[] {
  const half = (x: number) => 5 * thickness
    * (0.2969 * Math.sqrt(x) - 0.126 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4);
  const line = (x: number) => camber === 0 ? 0
    : x < camberAt ? camber / camberAt ** 2 * (2 * camberAt * x - x * x)
      : camber / (1 - camberAt) ** 2 * (1 - 2 * camberAt + 2 * camberAt * x - x * x);
  const slope = (x: number) => camber === 0 ? 0
    : x < camberAt ? 2 * camber / camberAt ** 2 * (camberAt - x) : 2 * camber / (1 - camberAt) ** 2 * (camberAt - x);
  // A four-digit section is thickest at three tenths of the chord, whatever its thickness.
  const centre: Point = [0.3, line(0.3)];
  const surface = (x: number, side: 1 | -1): Point => {
    const angle = Math.atan(slope(x)), t = half(x);
    return [x - side * t * Math.sin(angle) - centre[0], line(x) + side * t * Math.cos(angle) - centre[1]];
  };
  // Half cosine spacing, half even: pure cosine spacing would crowd the nose corners too close to pick apart.
  const stations = Array.from({ length: AIRFOIL_STATIONS }, (_, k) => {
    const t = k / (AIRFOIL_STATIONS - 1);
    return (t + (1 - Math.cos(Math.PI * t)) / 2) / 2;
  });
  const tailToNose = [...stations].reverse();
  // The tail and the nose are one corner each: the top's last station is the bottom's first.
  return [...tailToNose.map(x => surface(x, 1)), ...stations.slice(1, -1).map(x => surface(x, -1))];
}

/** The starting shape of the kind, wrapped around the cargo. `foil` sets the airfoil and is read only for it. */
export function startShape(kind: StartKind, foil: Airfoil): Point[] {
  const corners = kind === "teardrop" ? teardrop() : kind === "ellipse" ? ellipse() : kind === "wedge" ? wedge() : airfoil(foil);
  return wrap(corners);
}
