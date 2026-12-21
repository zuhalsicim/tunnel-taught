// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import breakPage from "../break.html?raw";
import page from "../index.html?raw";
import appBackendSource from "../src/app/backend.ts?raw";
import appBoardStateSource from "../src/app/board-state.ts?raw";
import appDomSource from "../src/app/dom.ts?raw";
import appHudSource from "../src/app/hud.ts?raw";
import appShareModalSource from "../src/app/share-modal.ts?raw";
import appStageCameraSource from "../src/app/stage-camera.ts?raw";
import appStorageSource from "../src/app/storage.ts?raw";
import boardSource from "../src/board.ts?raw";
import breakSource from "../src/break.ts?raw";
import cameraSource from "../src/camera.ts?raw";
import challengeSource from "../src/challenge.ts?raw";
import exam from "../src/data/exam.json";
import drafterSource from "../src/drafter.ts?raw";
import drafterControllerSource from "../src/drafter/controller.ts?raw";
import drafterDomSource from "../src/drafter/dom.ts?raw";
import drafterInputSource from "../src/drafter/input.ts?raw";
import drafterIoSource from "../src/drafter/io.ts?raw";
import drafterPaintSource from "../src/drafter/paint.ts?raw";
import drafterTypesSource from "../src/drafter/types.ts?raw";
import i18nSource from "../src/i18n.ts?raw";
import mainSource from "../src/main.ts?raw";
import panelSource from "../src/panel.ts?raw";
import panelControllerSource from "../src/panel/controller.ts?raw";
import panelDomSource from "../src/panel/dom.ts?raw";
import panelExtrasSource from "../src/panel/extras.ts?raw";
import panelInputSource from "../src/panel/input.ts?raw";
import panelPaintSource from "../src/panel/paint.ts?raw";
import pwaSource from "../src/pwa.ts?raw";
import shareSource from "../src/share.ts?raw";
import styleSource from "../src/style.css?raw";

// Two rows of the board are not AI designers: the cargo alone and the search that draws blind.
const NOT_AI = ["cargo", "random-search"];

describe("the descriptions in the head of the page", () => {
  it("name as many AI designers as the board has from this project", () => {
    const onBoard = exam.entries.filter(entry => !NOT_AI.includes(entry.id) && !("open" in entry)).length;
    const named = [...page.matchAll(/content="[^"]*?(\d+) AI designers/g)].map(match => Number(match[1]));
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

  it("uses safe DOM text APIs only, with zero em-dashes and zero banned buzzwords across web/", () => {
    const banned = [
      "Control" + " Plane",
      "Mission" + " Control",
      "Stu" + "dio",
      "Revolu" + "tionary",
      "Cutting-" + "edge",
      "World-" + "class",
      "Passio" + "nate",
      "De" + "lve",
      "Lever" + "age",
    ];
    const buzzwords = new RegExp(String.raw`\b(${banned.join("|")})\b`, "i");
    const sources: Record<string, string> = {
      "index.html": page,
      "break.html": breakPage,
      "style.css": styleSource,
      "main.ts": mainSource,
      "app/backend.ts": appBackendSource,
      "app/board-state.ts": appBoardStateSource,
      "app/dom.ts": appDomSource,
      "app/hud.ts": appHudSource,
      "app/share-modal.ts": appShareModalSource,
      "app/stage-camera.ts": appStageCameraSource,
      "app/storage.ts": appStorageSource,
      "board.ts": boardSource,
      "break.ts": breakSource,
      "camera.ts": cameraSource,
      "challenge.ts": challengeSource,
      "drafter.ts": drafterSource,
      "drafter/controller.ts": drafterControllerSource,
      "drafter/dom.ts": drafterDomSource,
      "drafter/input.ts": drafterInputSource,
      "drafter/io.ts": drafterIoSource,
      "drafter/paint.ts": drafterPaintSource,
      "drafter/types.ts": drafterTypesSource,
      "i18n.ts": i18nSource,
      "panel.ts": panelSource,
      "panel/controller.ts": panelControllerSource,
      "panel/dom.ts": panelDomSource,
      "panel/extras.ts": panelExtrasSource,
      "panel/input.ts": panelInputSource,
      "panel/paint.ts": panelPaintSource,
      "pwa.ts": pwaSource,
      "share.ts": shareSource,
    };
    for (const [name, text] of Object.entries(sources)) {
      expect(text, `${name} em-dash`).not.toContain("\u2014");
      expect(text, `${name} buzzwords`).not.toMatch(buzzwords);
      if (name.endsWith(".ts")) {
        expect(text, `${name} raw HTML sink`).not.toMatch(/\b(innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b/);
      }
    }
  });
});
