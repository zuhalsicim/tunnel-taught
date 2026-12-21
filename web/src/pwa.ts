// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Offline Progressive Web App installation prompt and service worker registration.

export interface BeforeInstallPromptEvent extends Event {
  prompt(): Promise<void>;
  readonly userChoice?: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
}

export interface InstallBinding {
  /** Current deferred install prompt, or null when hidden / already installed. */
  pending(): BeforeInstallPromptEvent | null;
  /** Removes window event listeners (used in tests). */
  dispose(): void;
}

/**
 * Wires a hidden-until-prompted "Install offline app" button to `beforeinstallprompt` and `appinstalled`.
 * The button stays `hidden` on browsers that do not fire `beforeinstallprompt` or when already installed.
 */
export function wireInstallButton(
  button: HTMLButtonElement | null,
  target: EventTarget = window,
): InstallBinding {
  let deferred: BeforeInstallPromptEvent | null = null;
  if (button) button.hidden = true;

  const onPrompt = (raw: Event) => {
    const candidate = raw as Partial<BeforeInstallPromptEvent>;
    if (typeof candidate.prompt !== "function") return;
    raw.preventDefault();
    deferred = raw as BeforeInstallPromptEvent;
    if (button) button.hidden = false;
  };

  const onInstalled = () => {
    deferred = null;
    if (button) button.hidden = true;
  };

  const onClick = async () => {
    const current = deferred;
    if (!current) return;
    deferred = null;
    if (button) button.hidden = true;
    try {
      await current.prompt();
      const choice = await current.userChoice;
      if (choice && choice.outcome === "dismissed") {
        // Browser consumed this prompt event; keep hidden until browser emits a fresh beforeinstallprompt.
      }
    } catch {
      // Prompt dismissed or unavailable.
    }
  };

  target.addEventListener("beforeinstallprompt", onPrompt);
  target.addEventListener("appinstalled", onInstalled);
  button?.addEventListener("click", onClick);

  return {
    pending: () => deferred,
    dispose() {
      target.removeEventListener("beforeinstallprompt", onPrompt);
      target.removeEventListener("appinstalled", onInstalled);
      button?.removeEventListener("click", onClick);
    },
  };
}

/** Registers `./sw.js` after page load on secure origins so offline visits work without blocking startup. */
export function registerOfflineWorker(
  win: Pick<Window, "addEventListener" | "location"> = window,
  nav: { readonly serviceWorker?: Pick<ServiceWorkerContainer, "register"> } = navigator,
): void {
  if (!nav.serviceWorker) return;
  const { protocol, hostname } = win.location;
  const secure = protocol === "https:" || hostname === "localhost" || hostname === "127.0.0.1";
  if (!secure) return;
  win.addEventListener("load", () => {
    nav.serviceWorker?.register("./sw.js", { scope: "./" }).catch(() => {
      // Private mode or blocked service workers degrade quietly to online mode.
    });
  }, { once: true });
}
