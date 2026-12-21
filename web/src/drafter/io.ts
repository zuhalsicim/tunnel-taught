// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import {
  downloadTextFile, exportFileName, parseDesign, readDesignFile, serializeDesignCsv, serializeDesignJson,
  type ParseDesignResult,
} from "../io.ts";
import type { Outline, Point, TunnelConfig } from "../tunnel/types.ts";
import type { DrafterDom } from "./dom.ts";

export interface DrafterIoCallbacks {
  activeOutline(): Outline;
  designName(): string | null;
  guessed(): number | null;
  onImported(points: Point[], name: string | null): void;
}

export function wireDrafterIo(dom: DrafterDom, config: TunnelConfig, cb: DrafterIoCallbacks) {
  let importToken = 0;

  function setPasteOpen(open: boolean): void {
    dom.pasteBox.hidden = !open;
    dom.pasteToggleButton.setAttribute("aria-expanded", String(open));
    if (open) dom.pasteText.focus({ preventScroll: true });
  }

  function applyImported(result: ParseDesignResult): boolean {
    if (!result.ok) {
      dom.say.textContent = result.error;
      return false;
    }
    const nextName = result.design.name ?? cb.designName();
    cb.onImported(result.design.points, nextName);
    const labelPart = result.design.name ? result.design.name + " " : "";
    dom.say.textContent = `Imported ${labelPart}(${result.design.points.length} points).`;
    return true;
  }

  async function importFile(file: File): Promise<void> {
    const token = ++importToken;
    const result = await readDesignFile(file, config);
    if (token !== importToken || !dom.dialog.open) return;
    applyImported(result);
  }

  dom.importButton.addEventListener("click", () => dom.importFileInput.click());
  dom.importFileInput.addEventListener("change", () => {
    const file = dom.importFileInput.files?.[0];
    dom.importFileInput.value = "";
    if (!file) return;
    void importFile(file);
  });

  dom.pasteToggleButton.addEventListener("click", () => setPasteOpen(Boolean(dom.pasteBox.hidden)));
  dom.pasteCancelButton.addEventListener("click", () => setPasteOpen(false));
  dom.pasteLoadButton.addEventListener("click", () => {
    importToken++;
    if (applyImported(parseDesign(dom.pasteText.value, config))) {
      dom.pasteText.value = "";
      setPasteOpen(false);
    }
  });

  dom.exportJsonButton.addEventListener("click", () => {
    const current = cb.activeOutline();
    const name = cb.designName();
    const content = serializeDesignJson(current, { name, schoolGuess: cb.guessed() });
    downloadTextFile(exportFileName(name, "json"), content, "application/json;charset=utf-8");
    dom.say.textContent = `Exported ${exportFileName(name, "json")}.`;
  });

  dom.exportCsvButton.addEventListener("click", () => {
    const current = cb.activeOutline();
    const name = cb.designName();
    const content = serializeDesignCsv(current, name);
    downloadTextFile(exportFileName(name, "csv"), content, "text/csv;charset=utf-8");
    dom.say.textContent = `Exported ${exportFileName(name, "csv")}.`;
  });

  dom.copyJsonButton.addEventListener("click", () => {
    const json = JSON.stringify(cb.activeOutline());
    navigator.clipboard.writeText(json).then(
      () => {
        dom.copyJsonButton.textContent = "Copied";
        dom.say.textContent = "Copied raw JSON coordinates to clipboard.";
        setTimeout(() => { dom.copyJsonButton.textContent = "Copy JSON"; }, 1600);
      },
      () => { dom.say.textContent = "Could not copy to clipboard."; },
    );
  });

  dom.canvasWrap.addEventListener("dragover", event => {
    if (!event.dataTransfer?.types.includes("Files")) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    dom.canvasWrap.classList.add("drop-active");
  });
  dom.canvasWrap.addEventListener("dragleave", event => {
    if (!dom.canvasWrap.contains(event.relatedTarget as Node | null)) {
      dom.canvasWrap.classList.remove("drop-active");
    }
  });
  dom.canvasWrap.addEventListener("drop", event => {
    event.preventDefault();
    dom.canvasWrap.classList.remove("drop-active");
    const file = event.dataTransfer?.files?.[0];
    if (!file) return;
    void importFile(file);
  });

  return {
    setPasteOpen,
    bumpImportToken: () => { importToken++; },
  };
}
