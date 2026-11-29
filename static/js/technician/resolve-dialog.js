// Modal that asks for a resolution summary before a ticket can be marked resolved.

import { $ } from "../core/dom.js";

/** Resolves with the summary text, or null if cancelled. */
export function askForResolution(initialText = "") {
  const dialog = $("#resolve-dialog");
  const field = $("#resolve-summary");
  field.value = initialText;
  dialog.returnValue = "";
  dialog.showModal();
  field.focus();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => {
      resolve(dialog.returnValue === "confirm" && field.value.trim() ? field.value.trim() : null);
    }, { once: true });
  });
}
