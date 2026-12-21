// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import fc from "fast-check";
import { describe, expect, it } from "vitest";
import {
  cargoOutline, clampToBox, fromPolar, History, holdsCargo, isSimple, MERGE_MS, mirrorPartners, moveCorner,
  moveProblem, nudged, round3, sameCorners, stepLength, toPolar,
} from "../src/edit.ts";
import { TUNNEL } from "../src/tunnel/config.ts";
import type { Point } from "../src/tunnel/types.ts";

fc.configureGlobal({ numRuns: 200, seed: 2026 });

const square: Point[] = [[-1, -1], [1, -1], [1, 1], [-1, 1]];

describe("a nudge", () => {
  it("moves a coordinate by exactly the step the panel names", () => {
    expect(nudged(0.123, 1, "plain")).toBe(0.133);
    expect(nudged(0.123, 1, "coarse")).toBe(0.223);
    expect(nudged(0.123, -1, "fine")).toBe(0.122);
    expect(stepLength("plain")).toBe(0.01);
    expect(stepLength("coarse")).toBe(0.1);
    expect(stepLength("fine")).toBe(0.001);
  });

  it("lands on the thousandth the step points to, from any coordinate the pen can write", () => {
    const thousandths = fc.integer({ min: -3000, max: 9000 });
    fc.assert(fc.property(thousandths, fc.integer({ min: -50, max: 50 }), (start, steps) => {
      const value = start / 1000;
      expect(nudged(value, steps, "plain")).toBe((start + 10 * steps) / 1000);
      expect(nudged(value, steps, "coarse")).toBe((start + 100 * steps) / 1000);
      expect(nudged(value, steps, "fine")).toBe((start + steps) / 1000);
    }));
  });

  it("leaves a coordinate it does not move as it is, and moves a finer one by the step as it is", () => {
    // A typed link can carry more than three decimals.
    expect(nudged(-1.2344, 0, "plain")).toBe(-1.2344);
    expect(nudged(-1.1234, 1, "plain")).toBeCloseTo(-1.1134, 12);
  });

  it("is undone by the opposite nudge", () => {
    fc.assert(fc.property(fc.integer({ min: -3000, max: 9000 }), start => {
      const value = start / 1000;
      expect(nudged(nudged(value, 1, "plain"), -1, "plain")).toBe(value);
    }));
  });
});

describe("the starting outline around the cargo", () => {
  const start = cargoOutline(16);

  it("holds the cargo, runs around once and is symmetric", () => {
    expect(start).toHaveLength(16);
    expect(holdsCargo(start)).toBe(true);
    expect(isSimple(start)).toBe(true);
    expect(mirrorPartners(start)).not.toBeNull();
  });

  it("starts straight downwind and keeps thousandths", () => {
    expect(start[0][1]).toBe(0);
    expect(start[0][0]).toBeGreaterThan(0.5);
    for (const [x, y] of start) {
      expect(round3(x)).toBe(x);
      expect(round3(y)).toBe(y);
    }
  });
});

describe("polar form around the cargo centre", () => {
  it("goes there and back", () => {
    const { r, theta } = toPolar([0, 1]);
    expect(r).toBe(1);
    expect(theta).toBe(90);
    expect(fromPolar(r, theta)).toEqual([0, 1]);
    expect(fromPolar(2, 180)).toEqual([-2, 0]);
  });

  it("turns any finite angle into a place, however many turns it holds", () => {
    expect(fromPolar(1, 450)).toEqual([0, 1]);
    for (const coordinate of fromPolar(1, 1e308)) expect(Number.isFinite(coordinate)).toBe(true);
  });
});

describe("two outlines", () => {
  it("are the same when their corners are, whatever arrays hold them", () => {
    expect(sameCorners(square, square.map(([x, y]): Point => [x, y]))).toBe(true);
    expect(sameCorners(square, moveCorner(square, 0, [-1, -1.001], null))).toBe(false);
    expect(sameCorners(square, square.slice(1))).toBe(false);
  });
});

describe("the build box", () => {
  it("holds a corner that leaves it, and says so", () => {
    expect(clampToBox([10, -3], TUNNEL)).toEqual({ point: [TUNNEL.xMax, -TUNNEL.yMax], held: true });
    expect(clampToBox([1, 1], TUNNEL)).toEqual({ point: [1, 1], held: false });
  });
});

describe("a simple outline", () => {
  it("is a square, not a bow tie", () => {
    expect(isSimple(square)).toBe(true);
    expect(isSimple([[-1, -1], [1, 1], [1, -1], [-1, 1]])).toBe(false);
  });

  it("may not touch itself or fold back", () => {
    // A corner pushed onto the opposite edge.
    expect(isSimple([[-1, -1], [1, -1], [1, 1], [0, -1], [-1, 1]])).toBe(false);
    // An edge that runs straight back over the one before it.
    expect(isSimple([[-1, -1], [1, -1], [0, -1], [0, 1]])).toBe(false);
  });

  it("ignores a corner placed on its neighbour", () => {
    expect(isSimple([[-1, -1], [1, -1], [1, -1], [1, 1], [-1, 1]])).toBe(true);
  });

  it("sees a wavy line closed straight back across its own waves", () => {
    // Some designers on the board wrote such a line; its closing edge cuts every wave.
    expect(isSimple([[-1, 0], [0, 0.1], [1, -0.1], [2, 0.1], [3, 0]])).toBe(false);
  });
});

describe("holding the cargo", () => {
  it("needs the centre inside and no edge through the cargo", () => {
    expect(holdsCargo(square)).toBe(true);
    expect(holdsCargo([[-0.4, -1], [1, -1], [1, 1], [-0.4, 1]])).toBe(false);
    expect(holdsCargo([[1, -1], [3, -1], [3, 1], [1, 1]])).toBe(false);
  });
});

describe("a move", () => {
  it("is refused when it would break a rule the outline keeps", () => {
    const crossed = moveCorner(square, 2, [1, -1.5], null);
    expect(moveProblem(square, crossed)).toBe("That would make the outline cross itself.");
    const cut = moveCorner(square, 0, [0.2, 0], null);
    expect(moveProblem(square, cut)).toBe("That would cut into the cargo.");
    expect(moveProblem(square, moveCorner(square, 2, [2, 1.5], null))).toBeNull();
  });

  it("is allowed on an outline that already breaks the rule", () => {
    const bowTie: Point[] = [[-1, -1], [1, 1], [1, -1], [-1, 1]];
    expect(moveProblem(bowTie, moveCorner(bowTie, 0, [-1.1, -1], null))).toBeNull();
  });
});

describe("the mirror lock", () => {
  const start = cargoOutline(16);
  const partners = mirrorPartners(start);

  it("pairs every corner with its mirror image and keeps axis corners to themselves", () => {
    expect(partners).not.toBeNull();
    expect(partners![0]).toBe(0);
    expect(partners![8]).toBe(8);
    expect(partners![3]).toBe(13);
    expect(partners![13]).toBe(3);
  });

  it("moves the partner to the mirror image", () => {
    const moved = moveCorner(start, 3, [1.2, 0.9], partners);
    expect(moved[3]).toEqual([1.2, 0.9]);
    expect(moved[13]).toEqual([1.2, -0.9]);
    expect(mirrorPartners(moved)).toEqual(partners);
  });

  it("keeps a corner on the axis on it", () => {
    expect(moveCorner(start, 0, [2, 0.4], partners)[0]).toEqual([2, 0]);
  });

  it("keeps any symmetric outline symmetric, whatever corner moves where", () => {
    fc.assert(fc.property(fc.integer({ min: 0, max: 15 }), fc.integer({ min: -3000, max: 9000 }),
      fc.integer({ min: -2000, max: 2000 }), (index, x, y) => {
        const moved = moveCorner(start, index, [x / 1000, y / 1000], partners);
        for (let a = 0; a < moved.length; a++) {
          const b = partners![a];
          expect(moved[b][0]).toBe(moved[a][0]);
          expect(moved[b][1]).toBe(0 - moved[a][1]);
        }
      }));
  });

  it("keeps one partner each for two corners a move has put on the same spot of the axis", () => {
    const rectangle: Point[] = [[-2, -1.5], [2, -1.5], [2, 1.5], [-2, 1.5]];
    const pairs = mirrorPartners(rectangle);
    const met = moveCorner(rectangle, 1, [2, 0], pairs);
    expect(met[2]).toEqual([2, 0]);
    expect(mirrorPartners(met)).not.toBeNull();
  });

  it("cannot be set for an outline that is not symmetric", () => {
    expect(mirrorPartners([[-1, -1], [1, -1], [1, 1.2], [-1, 1]])).toBeNull();
  });
});

describe("the history", () => {
  const shape = (outline: Point[] | null, label: string, own: boolean) =>
    ({ outline, name: "Your shape", label, own, entry: own ? "You" : null });

  it("makes one step of a run of nudges to one corner", () => {
    const history = new History();
    history.push(shape(null, "bare cargo", false), 0);
    history.push(shape(square, "moved point 3", true), 100, "point 3");
    history.push(shape(square, "moved point 3", true), 100 + MERGE_MS / 2, "point 3");
    history.push(shape(square, "moved point 3", true), 100 + MERGE_MS, "point 3");
    expect(history.steps).toHaveLength(2);
    history.push(shape(square, "moved point 4", true), 100 + MERGE_MS, "point 4");
    expect(history.steps).toHaveLength(3);
  });

  it("starts a new step after a pause, or when the key is missing", () => {
    const history = new History();
    history.push(shape(square, "moved point 3", true), 0, "point 3");
    history.push(shape(square, "moved point 3", true), MERGE_MS + 1, "point 3");
    history.push(shape(square, "dragged point 3", true), MERGE_MS + 2);
    history.push(shape(square, "dragged point 3", true), MERGE_MS + 3);
    expect(history.steps).toHaveLength(4);
  });

  it("does not merge into a step that was undone to", () => {
    const history = new History();
    history.push(shape(square, "a", true), 0, "point 1");
    history.push(shape(square, "b", true), 10, "point 2");
    history.undo();
    history.push(shape(square, "c", true), 20, "point 1");
    expect(history.steps.map(step => step.label)).toEqual(["a", "c"]);
  });

  it("undoes, redoes, jumps, and drops the undone steps on a new move", () => {
    const history = new History();
    for (const label of ["a", "b", "c"]) history.push(shape(square, label, true), 0);
    expect(history.undo()?.label).toBe("b");
    expect(history.undo()?.label).toBe("a");
    expect(history.undo()).toBeNull();
    expect(history.redo()?.label).toBe("b");
    expect(history.jump(2)?.label).toBe("c");
    history.jump(0);
    history.push(shape(square, "d", true), 0);
    expect(history.steps.map(step => step.label)).toEqual(["a", "d"]);
  });

  it("names the measured shape of the visitor's own with the least drag as the best", () => {
    const history = new History();
    const bigger: Point[] = [[-2, -1], [2, -1], [2, 1], [-2, 1]];
    history.measured(history.push(shape(square, "opened a designer's shape", false), 0), 1.0);
    history.measured(history.push(shape(bigger, "moved point 1", true), 0), 1.2);
    history.measured(history.push(shape(square, "moved point 2", true), 0), 1.1);
    history.push(shape(bigger, "moved point 3", true), 0);
    expect(history.best()).toEqual({ outline: square, drag: 1.1 });
  });

  it("keeps the best shape when the steps after an undo are dropped", () => {
    const history = new History();
    const bigger: Point[] = [[-2, -1], [2, -1], [2, 1], [-2, 1]];
    history.measured(history.push(shape(bigger, "a", true), 0), 1.2);
    history.measured(history.push(shape(square, "b", true), 0), 1.1);
    history.undo();
    history.push(shape(bigger, "c", true), 0);
    expect(history.steps.map(step => step.label)).toEqual(["a", "c"]);
    expect(history.best()).toEqual({ outline: square, drag: 1.1 });
  });
});
