import { describe, expect, it } from "vitest";
import page from "../index.html?raw";
import exam from "../src/data/exam.json";

// Two rows of the board are not AI designers: the cargo alone and the search that draws blind.
const NOT_AI = ["cargo", "random-search"];

describe("the descriptions in the head of the page", () => {
  // Entries of the open board are not counted: an entry changes no file but its own and those written from
  // the board, so it cannot change these sentences, and they speak of the designers this project sat.
  it("name as many AI designers as the board has from this project", () => {
    const onBoard = exam.entries.filter(entry => !NOT_AI.includes(entry.id) && !("open" in entry)).length;
    const named = [...page.matchAll(/content="[^"]*?(\d+) AI designers/g)].map(match => Number(match[1]));
    // The page's own description, the one for link previews and the one for X.
    expect(named).toEqual([onBoard, onBoard, onBoard]);
  });

  it("attributes the author in title, meta tags, visible links and Schema.org JSON-LD", () => {
    expect(page).not.toContain("\u2014");
    expect(page).toMatch(/<title>[^<]+\| Zuhal Karadavut<\/title>/);
    expect(page).toContain('<meta name="author" content="Zuhal Karadavut">');
    expect(page).toContain('<link rel="canonical" href="https://zuhalsicimkaradavut.com/tunnel-taught/">');
    expect(page).toContain('<a href="https://zuhalsicimkaradavut.com/">Zuhal Karadavut</a>');

    const block = page.match(/<script type="application\/ld\+json">\s*([\s\S]*?)\s*<\/script>/);
    expect(block).not.toBeNull();
    const schema = JSON.parse(block![1]);
    expect(schema["@context"]).toBe("https://schema.org");
    expect(schema["@type"]).toBe("WebApplication");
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
