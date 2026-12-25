// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { afterEach, describe, expect, it, vi } from "vitest";
import exam from "../src/data/exam.json";
import { addSwitch, GERMAN, localizeNode, pickLang, speak, translate, TURKISH, type Lang, type Table } from "../src/i18n.ts";

describe("pickLang", () => {
  it("lets the address win over the stored choice and the browser", () => {
    expect(pickLang("?lang=de", "en", ["en-US"])).toBe("de");
    expect(pickLang("?lang=tr", "en", ["de-DE"])).toBe("tr");
    expect(pickLang("?lang=en", "de", ["de-DE"])).toBe("en");
    expect(pickLang("?lang=en", "tr", ["tr-TR"])).toBe("en");
  });
  it("uses the stored choice, then the browser", () => {
    expect(pickLang("", "de", ["en-US"])).toBe("de");
    expect(pickLang("", "tr", ["en-US"])).toBe("tr");
    expect(pickLang("", null, ["de-AT", "en"])).toBe("de");
    expect(pickLang("", null, ["tr-TR", "de"])).toBe("tr");
    expect(pickLang("", null, ["tr"])).toBe("tr");
    expect(pickLang("", null, ["fr-FR", "de"])).toBe("en");
    expect(pickLang("?lang=fr", "nonsense", [])).toBe("en");
  });
});

describe("translate", () => {
  it("knows the fixed texts and keeps the spaces around a piece next to a link", () => {
    expect(translate("Wrap the cargo. Least drag wins.")).toBe("Verkleide die Last. Der geringste Widerstand gewinnt.");
    expect(translate("Copy PNG card")).toBe("Karte als PNG kopieren");
    expect(translate(" · Built by ")).toBe(" · Gebaut von ");
  });

  it("writes numbers with a decimal comma, but leaves model names alone", () => {
    expect(translate("1.103")).toBe("1,103");
    expect(translate("~1.52")).toBe("~1,52");
    expect(translate("GPT-6.2 Astra")).toBeNull();
    expect(translate("Unlocked 1 shape (down to GPT-6.2 Astra). 3 of 41 unlocked. Next to unlock: LFM3-1.7B (1.103)."))
      .toBe("1 Form freigeschaltet (bis hinunter zu GPT-6.2 Astra). 3 von 41 freigeschaltet. Als Nächstes: LFM3-1.7B (1,103).");
  });

  it("translates the sentences the race writes while it runs", () => {
    expect(translate("measuring, 12.4 % less drag than the bare cargo so far"))
      .toBe("misst, bisher 12,4 % weniger Widerstand als die nackte Last");
    expect(translate("26.9 % less drag than the bare cargo.")).toBe("26,9 % weniger Widerstand als die nackte Last.");
    expect(translate("Pressure 0.81 (73 %) · Friction 0.29 (27 %) · Steady wake"))
      .toBe("Druck 0,81 (73 %) · Reibung 0,29 (27 %) · ruhiger Nachlauf");
    expect(translate("Rank #4 of 43 · Beat 30 of 37 AI designers (including Claude Opus, Grok 4.7)."))
      .toBe("Rang 4 von 43 · 30 von 37 KI-Designern geschlagen (darunter Claude Opus, Grok 4.7).");
    expect(translate("Practice judge, the tunnel of this page: 1.120. Among the designers' typical shapes in the same tunnel, "
      + "place 5 of 41, just behind Claude Fable (1.105). The long search's winner reads 1.090 here."))
      .toBe("Übungsrichter, der Kanal dieser Seite: 1,120. Unter den typischen Formen der Designer im selben Kanal: "
        + "Platz 5 von 41, knapp hinter Claude Fable (1,105). Der Sieger der langen Suche hat hier 1,090.");
  });

  it("finds the exam note followed by the line on where the flow runs", () => {
    const german = translate(exam.note + " The flow is computed on your graphics card (WebGPU).");
    expect(german).toMatch(/^Erste Prüfung, 5\. und 6\. Dezember 2026\./);
    expect(german).toMatch(/Die Strömung wird auf deiner Grafikkarte berechnet \(WebGPU\)\.$/);
  });

  it("never translates German again, so the page watcher cannot loop", () => {
    for (const english of ["Wrap the cargo. Least drag wins.", "1.103", "measuring, 3.0 % more drag than the bare cargo so far",
      "Pressure 0.81 (73 %) · Friction 0.29 (27 %) · Shedding ±0.12", "0 of 41 designer shapes unlocked. Measure a shape of your own to start unlocking the leaderboard."]) {
      const german = translate(english);
      expect(german).not.toBeNull();
      expect(translate(german!)).toBeNull();
    }
  });

  it("leaves a text it does not know as it is", () => {
    expect(translate("Some sentence added later")).toBeNull();
    expect(translate("   ")).toBeNull();
  });
});

describe("translate, after review", () => {
  it("finds the no-card-time message whose trailing space sits before the desk link", () => {
    expect(translate("No official score: Hugging Face has no free card time left today for calls from this page at your address. Copy the outline and paste it at "))
      .toBe("Kein offizieller Wert: Hugging Face hat heute keine freie Rechenzeit mehr für Aufrufe von dieser Seite unter deiner Adresse. Kopiere die Hülle und füge sie selbst bei ");
  });
  it("writes an official drag with its spread in German", () => {
    expect(translate("1.103 ±0.004")).toBe("1,103 ±0,004");
  });

  it("translates the new zoom, mirror-draw, and progress strings without looping", () => {
    for (const english of [
      "Mirror",
      "Move pts",
      "Blunt wall",
      "Reverse drop",
      "Surprise me",
      "Next to beat: LFM3 1.7B (as it comes) (1.539) · 0.042 to go",
      "Attempt #4 · Personal best 1.210 · 0.035 better than last run.",
      "Attempt #1 · Personal best 1.410 · First score recorded.",
    ]) {
      const german = translate(english);
      expect(german, english).not.toBeNull();
      expect(translate(german!), german!).toBeNull();
    }
  });

  it("translates Card 1 and Card 2 inline text nodes cleanly without looping", () => {
    const card1 = [
      "Tap ", "Focus", " or pinch to zoom into the cargo. Try ", "Mirror",
      " to trace just one side, then refine inside ", "Outline editor",
      " with ", "Where to push", " hints.",
    ];
    expect(card1.map(text => translate(text)).join("")).toBe(
      "Tippe auf Fokus oder zoome mit zwei Fingern auf die Last. Nutze Spiegeln"
      + ", um nur eine Seite zu zeichnen, und verfeinere die Form dann im Hülleneditor"
      + " mit Wo drücken? als Hinweis.",
    );

    const card2 = [
      "Copy the wind-tunnel prompt into ChatGPT, Claude, Gemini, or any local model. Paste its JSON outline into ",
      "Outline editor → Paste",
      " and watch it race live.",
    ];
    expect(card2.map(text => translate(text)).join("")).toBe(
      "Kopiere den Windkanal-Prompt in ChatGPT, Claude, Gemini oder ein beliebiges lokales Modell."
      + " Füge seine JSON-Hülle unter Hülleneditor → Einfügen ein und sieh zu, wie es live antritt.",
    );

    for (const node of [...card1, ...card2]) {
      const german = translate(node);
      expect(german, node).not.toBeNull();
      expect(translate(german!), german!).toBeNull();
    }
  });
});

describe("translation tables", () => {
  it("leaves strings untranslated with the empty Turkish table", () => {
    expect(translate("Wrap the cargo. Least drag wins.", TURKISH)).toBeNull();
    expect(translate("1.103", TURKISH)).toBeNull();
    expect(translate("   ", TURKISH)).toBeNull();
  });

  it("translates with the table it is given, keeping surrounding spaces", () => {
    const custom: Table = {
      exact: new Map([["Hello", "Merhaba"]]),
      patterns: [[/^Count (\d+)$/, n => `Sayi ${n}`]],
    };
    expect(translate(" Hello ", custom)).toBe(" Merhaba ");
    expect(translate("Count 3", custom)).toBe("Sayi 3");
    expect(translate("Wrap the cargo. Least drag wins.", custom)).toBeNull();
  });
});

describe("addSwitch", () => {
  afterEach(() => vi.unstubAllGlobals());

  it.each<[Lang, Array<{ lang: Lang; text: string; href: string }>]>([
    ["en", [
      { lang: "de", text: "Deutsch", href: "/tunnel-taught/?lang=de#shape" },
      { lang: "tr", text: "Türkçe", href: "/tunnel-taught/?lang=tr#shape" },
    ]],
    ["de", [
      { lang: "en", text: "English", href: "/tunnel-taught/?lang=en#shape" },
      { lang: "tr", text: "Türkçe", href: "/tunnel-taught/?lang=tr#shape" },
    ]],
    ["tr", [
      { lang: "en", text: "English", href: "/tunnel-taught/?lang=en#shape" },
      { lang: "de", text: "Deutsch", href: "/tunnel-taught/?lang=de#shape" },
    ]],
  ])("on %s links to the other two languages and stores the click", (current, expected) => {
    interface FakeLink {
      tag: string;
      href: string;
      lang: string;
      hreflang: string;
      textContent: string;
      listeners: Record<string, () => void>;
      addEventListener: (event: string, fn: () => void) => void;
    }
    const appended: FakeLink[] = [];
    const stored: Array<[string, string]> = [];
    vi.stubGlobal("location", { href: `https://example.com/tunnel-taught/?lang=${current}#shape` });
    vi.stubGlobal("localStorage", { setItem: (k: string, v: string) => stored.push([k, v]) });
    vi.stubGlobal("document", {
      createElement: (tag: string): FakeLink => {
        const listeners: Record<string, () => void> = {};
        return {
          tag, href: "", lang: "", hreflang: "", textContent: "", listeners,
          addEventListener: (event, fn) => { listeners[event] = fn; },
        };
      },
    });
    const nav = { append: (...nodes: FakeLink[]) => appended.push(...nodes) } as unknown as HTMLElement;

    addSwitch(nav, current);

    expect(appended.map(a => ({ tag: a.tag, lang: a.lang, hreflang: a.hreflang, text: a.textContent, href: a.href })))
      .toEqual(expected.map(item => ({ tag: "a", lang: item.lang, hreflang: item.lang, text: item.text, href: item.href })));

    for (const a of appended) a.listeners.click!();
    expect(stored).toEqual(expected.map(item => ["tunnel-taught-lang", item.lang]));
  });
});

describe("speak and localizeNode", () => {
  class FakeNode {
    nodeType: number;
    nodeValue: string | null;
    parentElement: FakeElement | null;
    childNodes: FakeNode[] = [];
    constructor(nodeType: number, nodeValue: string | null, parentElement: FakeElement | null = null) {
      this.nodeType = nodeType;
      this.nodeValue = nodeValue;
      this.parentElement = parentElement;
    }
  }

  class FakeElement extends FakeNode {
    tagName: string;
    attrs = new Map<string, string>();
    constructor(tagName: string, attrs: Record<string, string> = {}, children: FakeNode[] = []) {
      super(1, null);
      this.tagName = tagName;
      for (const [k, v] of Object.entries(attrs)) this.attrs.set(k, v);
      this.childNodes = children;
      for (const child of children) child.parentElement = this;
    }
    getAttribute(name: string): string | null { return this.attrs.get(name) ?? null; }
    setAttribute(name: string, value: string): void { this.attrs.set(name, value); }
    closest(): FakeElement | null {
      return this.attrs.get("translate") === "no" ? this : this.parentElement?.closest() ?? null;
    }
  }

  const text = (value: string) => new FakeNode(3, value);

  const stubDom = (initialLang = "en") => {
    const documentElement = { lang: initialLang };
    const doc = { documentElement, title: "" };
    vi.stubGlobal("Node", { TEXT_NODE: 3 });
    vi.stubGlobal("Element", FakeElement);
    vi.stubGlobal("document", doc);
    vi.stubGlobal("MutationObserver", class {
      observe() {}
      disconnect() {}
    });
    return doc;
  };

  afterEach(() => vi.unstubAllGlobals());

  it("keeps documentElement.lang as 'en' for Turkish and leaves untranslated elements unmarked", () => {
    const doc = stubDom("en");
    const button = new FakeElement("BUTTON", { title: "Race it" }, [text("Race it")]);
    const root = new FakeElement("BODY", {}, [button]);

    speak(root as unknown as HTMLElement, "tr");

    expect(doc.documentElement.lang).toBe("en");
    expect(button.getAttribute("lang")).toBeNull();
    expect(button.childNodes[0]!.nodeValue).toBe("Race it");
  });

  it("sets lang='tr' on elements whose text or attribute is translated, not on untranslated ones", () => {
    stubDom("en");
    const translatedText = new FakeElement("SPAN", {}, [text("Hello")]);
    const translatedAttr = new FakeElement("INPUT", { placeholder: "Name" });
    const untranslated = new FakeElement("A", { title: "GitHub" }, [text("GitHub")]);
    const root = new FakeElement("DIV", {}, [translatedText, translatedAttr, untranslated]);
    const trTable: Table = {
      exact: new Map([["Hello", "Merhaba"], ["Name", "Ad"]]),
      patterns: [],
    };

    localizeNode(root as unknown as Node, trTable, "tr");

    expect(translatedText.childNodes[0]!.nodeValue).toBe("Merhaba");
    expect(translatedText.getAttribute("lang")).toBe("tr");
    expect(translatedAttr.getAttribute("placeholder")).toBe("Ad");
    expect(translatedAttr.getAttribute("lang")).toBe("tr");
    expect(untranslated.childNodes[0]!.nodeValue).toBe("GitHub");
    expect(untranslated.getAttribute("lang")).toBeNull();
    expect(root.getAttribute("lang")).toBeNull();
  });

  it("still sets documentElement.lang = 'de' for German without marking individual elements", () => {
    const doc = stubDom("en");
    const button = new FakeElement("BUTTON", {}, [text("Race it")]);
    const root = new FakeElement("BODY", {}, [button]);

    speak(root as unknown as HTMLElement, "de");

    expect(doc.documentElement.lang).toBe("de");
    expect(button.childNodes[0]!.nodeValue).toBe("Spielen");
    expect(button.getAttribute("lang")).toBeNull();
    expect(doc.title).toBe(GERMAN.title);
  });
});
