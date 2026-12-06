import { describe, expect, it } from "vitest";
import page from "../index.html?raw";
import exam from "../src/data/exam.json";

// Two rows of the board are not AI designers: the cargo alone and the search that draws blind.
const NOT_AI = ["cargo", "random-search"];

describe("the descriptions in the head of the page", () => {
  it("name as many AI designers as the board has", () => {
    const onBoard = exam.entries.filter(entry => !NOT_AI.includes(entry.id)).length;
    const named = [...page.matchAll(/content="[^"]*?(\d+) AI designers/g)].map(match => Number(match[1]));
    // The page's own description, the one for link previews and the one for X.
    expect(named).toEqual([onBoard, onBoard, onBoard]);
  });
});
