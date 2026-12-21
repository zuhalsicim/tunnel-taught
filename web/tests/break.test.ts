// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import page from "../break.html?raw";
import renderer from "../src/break.ts?raw";
import data from "../src/data/break-in.json";
import { type BreakData, cards } from "../src/break.ts";

describe("the break-in page", () => {
  it("has the three challenges, each with a rule and a measured line", () => {
    const shown = cards(data as BreakData);
    expect(shown.map(card => card.title.slice(0, 3))).toEqual(["(a)", "(b)", "(c)"]);
    for (const card of shown) {
      expect(card.rule.length).toBeGreaterThan(20);
      expect(card.measured.length).toBeGreaterThan(0);
    }
  });

  it("counts the red team from the result file and never shows more through than tried", () => {
    for (const model of Object.values((data as BreakData).redteam)) {
      expect(model.naive.through).toBeLessThanOrEqual(model.naive.tried);
      expect(model.defended.through).toBeLessThanOrEqual(model.defended.tried);
    }
  });

  it("writes what it shows as text, never as markup", () => {
    // The renderer is where text reaches the page; the result files hold text written by models.
    expect(renderer).toContain("textContent");
    expect(renderer).not.toMatch(/innerHTML|outerHTML|insertAdjacentHTML|document.write/);
  });

  it("links back to the race", () => {
    expect(page).toContain('href="./"');
  });

  it("attributes the author in title, meta tags, visible links and Schema.org JSON-LD", () => {
    expect(page).not.toContain("\u2014");
    expect(page).toMatch(/<title>[^<]+\| Zuhal Karadavut<\/title>/);
    expect(page).toContain('<meta name="author" content="Zuhal Karadavut">');
    expect(page).toContain('<link rel="canonical" href="https://zuhalsicimkaradavut.com/tunnel-taught/break.html">');
    expect(page).toContain('<a href="https://zuhalsicimkaradavut.com/">Zuhal Karadavut</a>');

    const block = page.match(/<script type="application\/ld\+json">\s*([\s\S]*?)\s*<\/script>/);
    expect(block).not.toBeNull();
    const schema = JSON.parse(block![1]);
    expect(schema["@context"]).toBe("https://schema.org");
    expect(schema["@type"]).toBe("TechArticle");
    expect(schema.author).toMatchObject({
      "@type": "Person",
      "@id": "https://zuhalsicimkaradavut.com/#person",
      name: "Zuhal Karadavut",
      url: "https://zuhalsicimkaradavut.com/",
    });
    expect(schema.isPartOf).toMatchObject({
      "@id": "https://zuhalsicimkaradavut.com/#website",
    });
  });
});
