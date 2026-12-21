// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Offline cache worker for Tunnel-Taught.
// scripts/stamp-sw.mjs expands PRECACHE_URLS with hashed dist/assets/* bundles during `npm run build`.
const CACHE_NAME = "tunnel-taught-v1.0.0";
const PRECACHE_URLS = [
  "./",
  "./index.html",
  "./break.html",
  "./manifest.webmanifest",
  "./icon.svg",
  "./icon-192.png",
  "./icon-512.png",
  "./apple-touch-icon.png",
  "./school/guesser.bin",
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(async cache => {
      await Promise.all(
        PRECACHE_URLS.map(async url => {
          const response = await fetch(url, { cache: "no-cache" });
          if (response.ok) await cache.put(url, response);
        }),
      );
      await self.skipWaiting();
    }),
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(async keys => {
      await Promise.all(keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key)));
      await self.clients.claim();
    }),
  );
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  if (req.mode === "navigate") {
    event.respondWith(
      (async () => {
        try {
          const res = await fetch(req);
          if (res.ok) {
            const cache = await caches.open(CACHE_NAME);
            await cache.put(req, res.clone());
          }
          return res;
        } catch {
          const cached = (await caches.match(req, { ignoreSearch: true }))
            ?? (await caches.match("./index.html", { ignoreSearch: true }))
            ?? (await caches.match("./", { ignoreSearch: true }));
          return cached ?? new Response("Offline", { status: 503, statusText: "Offline" });
        }
      })(),
    );
    return;
  }

  event.respondWith(
    (async () => {
      const cached = await caches.match(req, { ignoreSearch: true });
      if (cached) return cached;
      try {
        const res = await fetch(req);
        if (res.ok) {
          const cache = await caches.open(CACHE_NAME);
          await cache.put(req, res.clone());
        }
        return res;
      } catch {
        return (await caches.match(req, { ignoreSearch: true }))
          ?? new Response("Offline", { status: 503, statusText: "Offline" });
      }
    })(),
  );
});
