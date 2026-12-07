import { describe, expect, it } from "vitest";
import page from "../index.html?raw";
import main from "../src/main.ts?raw";
import panel from "../src/panel.ts?raw";

// The scripts find their elements by id and throw at load when one is missing, which would leave the whole
// page dead. Every id they ask for has to be in the page, as the kind of element they ask for.
const TAGS: Record<string, string> = {
  HTMLButtonElement: "button", HTMLCanvasElement: "canvas", HTMLDetailsElement: "details",
  HTMLInputElement: "input", HTMLOListElement: "ol",
};

/** The tag of the element whose id attribute is `id`. A data-id with that value is not it. */
function tagOf(id: string, html = page): string | null {
  return html.match(new RegExp(String.raw`<(\w+)[^>]*\sid="${id}"`))?.[1] ?? null;
}

describe("the page and its scripts", () => {
  it("find an element by its id attribute only", () => {
    expect(tagOf("mirror", '<input data-id="mirror">')).toBeNull();
    expect(tagOf("mirror", '<input type="checkbox" id="mirror">')).toBe("input");
  });

  it("has every element the scripts look up, of the kind they expect", () => {
    const asked = [...(main + panel).matchAll(/byId\("([\w-]+)", (\w+)\)/g)];
    expect(asked.length).toBeGreaterThan(20);
    for (const [, id, kind] of asked) {
      const tag = tagOf(id);
      expect(tag, "#" + id).not.toBeNull();
      if (TAGS[kind]) expect(tag, "#" + id).toBe(TAGS[kind]);
    }
  });
});

describe("the Design panel", () => {
  it("can be collapsed, and names every field for a screen reader", () => {
    expect(tagOf("design")).toBe("details");
    for (const id of ["point-x", "point-y", "point-r", "point-t"]) {
      // Each number field sits inside its own label.
      expect(page).toMatch(new RegExp(`<label>[^<]+<input id="${id}"`));
    }
  });

  it("announces the picked point and every refusal", () => {
    expect(page).toMatch(/id="point-name" aria-live="polite"/);
    expect(page).toMatch(/id="design-say" role="status"/);
  });

  it("tells the canvas's keyboard use to assistive technology", () => {
    expect(page).toMatch(/<canvas id="view"[^>]*aria-label="[^"]*Tab picks a point[^"]*"[^>]*aria-describedby="step-size"/);
  });
});
