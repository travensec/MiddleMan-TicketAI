// Collapsible ticket panels. Open/closed state is remembered per panel across
// tickets and visits, so each technician keeps the layout they prefer.

import { $$ } from "../core/dom.js";
import { storage } from "../core/storage.js";

const STORAGE_KEY = "panels";
// Most important information starts open; the rest starts collapsed.
const DEFAULT_OPEN = { conversation: true, details: true, diagnosis: true };

export function initPanels(root) {
  const saved = storage.getJSON(STORAGE_KEY, {});
  for (const panel of $$("[data-panel]", root)) {
    const name = panel.dataset.panel;
    const head = panel.querySelector(".panel-head");
    setOpen(panel, saved[name] ?? DEFAULT_OPEN[name] ?? false);
    head.addEventListener("click", () => {
      const open = panel.classList.contains("collapsed");
      setOpen(panel, open);
      storage.setJSON(STORAGE_KEY, { ...storage.getJSON(STORAGE_KEY, {}), [name]: open });
    });
  }
}

/** Open a panel for this view only, without changing the saved preference. */
export function openPanel(panel) { setOpen(panel, true); }

function setOpen(panel, open) {
  panel.classList.toggle("collapsed", !open);
  panel.querySelector(".panel-head").setAttribute("aria-expanded", String(open));
}

