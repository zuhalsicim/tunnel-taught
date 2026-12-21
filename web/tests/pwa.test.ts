// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import breakPage from "../break.html?raw";
import racePage from "../index.html?raw";
import iconSvg from "../public/icon.svg?raw";
import manifestRaw from "../public/manifest.webmanifest?raw";
import swSource from "../public/sw.js?raw";
import { registerOfflineWorker, wireInstallButton, type BeforeInstallPromptEvent } from "../src/pwa.ts";
import styleCss from "../src/style.css?raw";

describe("mobile responsiveness and offline PWA assets", () => {
  it("configures mobile viewport-fit=cover, safe-area padding, coarse 44px tap targets, and manifest links", () => {
    for (const html of [racePage, breakPage]) {
      expect(html).toContain('<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">');
      expect(html).toContain('<meta name="theme-color" content="#faf8f5">');
      expect(html).toContain('<link rel="manifest" href="./manifest.webmanifest">');
      expect(html).toContain('<link rel="apple-touch-icon" sizes="180x180" href="./apple-touch-icon.png">');
      expect(html).toContain('<link rel="icon" type="image/svg+xml" href="./icon.svg">');
      expect(html).toMatch(/<button id="install-app"[^>]*\shidden>Install offline app<\/button>/);
    }
    expect(styleCss).toContain("env(safe-area-inset-top)");
    expect(styleCss).toContain("env(safe-area-inset-bottom)");
    expect(styleCss).toContain("@media (pointer: coarse)");
    expect(styleCss).toContain("min-height: 44px");
    expect(styleCss).toMatch(/#view\s*\{[^}]*touch-action:\s*none/);
    expect(styleCss).not.toContain("box-shadow");
  });

  it("ships a valid standalone manifest.webmanifest and warm-paper geometric SVG icon", () => {
    const manifest = JSON.parse(manifestRaw) as {
      name: string;
      display: string;
      start_url: string;
      scope: string;
      background_color: string;
      theme_color: string;
      icons: { src: string; sizes: string; type: string }[];
    };
    expect(manifest.name).toBe("Tunnel-Taught");
    expect(manifest.display).toBe("standalone");
    expect(manifest.start_url).toBe("./");
    expect(manifest.scope).toBe("./");
    expect(manifest.background_color).toBe("#faf8f5");
    expect(manifest.theme_color).toBe("#faf8f5");
    expect(manifest.icons.map(i => i.src)).toEqual(["./icon.svg", "./icon-192.png", "./icon-512.png"]);

    expect(iconSvg).toContain("#faf8f5");
    expect(iconSvg).toContain("#1f6f54");
    expect(iconSvg).toContain("#141619");
  });

  it("keeps Install offline app hidden until beforeinstallprompt and hides it after install", async () => {
    const target = new EventTarget();
    let clickHandler: (() => Promise<void>) | null = null;
    const button = {
      hidden: false,
      addEventListener(type: string, cb: () => Promise<void>) {
        if (type === "click") clickHandler = cb;
      },
      removeEventListener() {},
    } as unknown as HTMLButtonElement;

    const binding = wireInstallButton(button, target);
    expect(button.hidden).toBe(true);
    expect(binding.pending()).toBeNull();

    let prompted = 0;
    const promptEvent = Object.assign(new Event("beforeinstallprompt", { cancelable: true }), {
      prompt: async () => { prompted++; },
      userChoice: Promise.resolve({ outcome: "accepted" as const, platform: "web" }),
    }) as BeforeInstallPromptEvent;

    target.dispatchEvent(promptEvent);
    expect(promptEvent.defaultPrevented).toBe(true);
    expect(button.hidden).toBe(false);
    expect(binding.pending()).toBe(promptEvent);

    await clickHandler!();
    expect(prompted).toBe(1);
    expect(button.hidden).toBe(true);

    // Re-prompt then fire appinstalled.
    target.dispatchEvent(promptEvent);
    expect(button.hidden).toBe(false);
    target.dispatchEvent(new Event("appinstalled"));
    expect(button.hidden).toBe(true);
    expect(binding.pending()).toBeNull();
    binding.dispose();
  });

  it("registers ./sw.js on load for https and localhost origins", () => {
    const registered: { url: string; scope?: string }[] = [];
    let onLoad: (() => void) | null = null;
    registerOfflineWorker(
      {
        location: { protocol: "https:", hostname: "zuhalsicimkaradavut.com" } as Location,
        addEventListener(type: string, listener: EventListenerOrEventListenerObject) {
          if (type === "load" && typeof listener === "function") onLoad = () => listener(new Event("load"));
        },
      },
      {
        serviceWorker: {
          register: async (url: string | URL, opts?: RegistrationOptions) => {
            registered.push({ url: String(url), scope: opts?.scope });
            return {} as ServiceWorkerRegistration;
          },
        },
      },
    );
    expect(onLoad).not.toBeNull();
    onLoad!();
    expect(registered).toEqual([{ url: "./sw.js", scope: "./" }]);
  });

  it("executes sw.js with tunnel-taught-v1.0.0, ignoreSearch, res.ok navigation guard, and 503 offline fallback", async () => {
    expect(swSource).toContain('const CACHE_NAME = "tunnel-taught-v1.0.0";');

    const base = "https://zuhalsicimkaradavut.com/tunnel-taught/";
    const resolveKey = (input: Request | string, ignoreSearch = false): string => {
      const raw = typeof input === "string" ? new URL(input, base).href : input.url;
      if (!ignoreSearch) return raw;
      const u = new URL(raw);
      u.search = "";
      return u.href;
    };

    const stores = new Map<string, Map<string, Response>>();
    const mockCaches = {
      async open(name: string) {
        if (!stores.has(name)) stores.set(name, new Map());
        const store = stores.get(name)!;
        return {
          async put(req: Request | string, res: Response) {
            store.set(resolveKey(req, false), res.clone());
          },
        };
      },
      async keys() {
        return [...stores.keys()];
      },
      async delete(name: string) {
        return stores.delete(name);
      },
      async match(req: Request | string, opts?: { ignoreSearch?: boolean }) {
        const wanted = resolveKey(req, Boolean(opts?.ignoreSearch));
        for (const store of stores.values()) {
          for (const [key, res] of store.entries()) {
            const candidate = opts?.ignoreSearch ? resolveKey(key, true) : key;
            if (candidate === wanted) return res.clone();
          }
        }
        return undefined;
      },
    };

    let online = true;
    let navStatus = 200;
    const mockFetch = async (input: Request | string) => {
      if (!online) throw new TypeError("offline");
      const url = typeof input === "string" ? new URL(input, base).href : input.url;
      if (navStatus !== 200) return new Response("Server Error", { status: navStatus });
      return new Response(`content-for:${url}`, { status: 200 });
    };

    const handlers = new Map<string, (event: Record<string, unknown>) => void>();
    const selfScope = {
      location: new URL(base),
      skipWaiting: async () => {},
      clients: { claim: async () => {} },
      addEventListener(type: string, cb: (event: Record<string, unknown>) => void) {
        handlers.set(type, cb);
      },
    };

    // Evaluate sw.js inside an isolated scope with mocked self, caches, and fetch.
    const runner = new Function("self", "caches", "fetch", swSource);
    runner(selfScope, mockCaches, mockFetch);

    // 1. Install precaches assets under tunnel-taught-v1.0.0.
    let installPromise: Promise<unknown> | null = null;
    handlers.get("install")!({
      waitUntil(p: Promise<unknown>) { installPromise = p; },
    });
    await installPromise;
    expect(stores.has("tunnel-taught-v1.0.0")).toBe(true);

    // 2. Navigation 502 response is NOT cached (guarded by `if (res.ok)`).
    navStatus = 502;
    let navResponsePromise: Promise<Response> | null = null;
    const badNavReq = { method: "GET", url: `${base}index.html`, mode: "navigate" } as Request;
    handlers.get("fetch")!({
      request: badNavReq,
      respondWith(p: Promise<Response>) { navResponsePromise = p; },
    });
    const badRes = await navResponsePromise!;
    expect(badRes.status).toBe(502);

    // 3. Offline navigation with query string (?lang=de) matches precached index.html via ignoreSearch: true.
    online = false;
    navStatus = 200;
    let offlineNavPromise: Promise<Response> | null = null;
    const queryNavReq = { method: "GET", url: `${base}index.html?lang=de`, mode: "navigate" } as Request;
    handlers.get("fetch")!({
      request: queryNavReq,
      respondWith(p: Promise<Response>) { offlineNavPromise = p; },
    });
    const cachedHtml = await offlineNavPromise!;
    expect(cachedHtml.status).toBe(200);
    expect(await cachedHtml.text()).toContain("index.html");

    // 4. Offline uncached asset miss returns HTTP 503 Response("Offline") instead of undefined.
    let missPromise: Promise<Response> | null = null;
    const missReq = { method: "GET", url: `${base}never-cached.bin`, mode: "cors" } as Request;
    handlers.get("fetch")!({
      request: missReq,
      respondWith(p: Promise<Response>) { missPromise = p; },
    });
    const missRes = await missPromise!;
    expect(missRes).toBeInstanceOf(Response);
    expect(missRes.status).toBe(503);
    expect(await missRes.text()).toBe("Offline");
  });
});
