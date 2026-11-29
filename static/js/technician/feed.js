// "Recent activity" on the dashboard: ticket milestones only (escalations, early
// warnings, assignments, reopens, closures). Re-renders only when an item is added.

import { $, html, raw } from "../core/dom.js";
import { agoHtml, fillTimers } from "../core/format.js";

const ICONS = {
  early_warning: ["!", "warn"], escalated: ["↑", "esc"], technician_assigned: ["✓", ""],
  technician_unassigned: ["↩", "esc"], reopened: ["↺", "esc"], resolution_confirmed: ["✓", "done"],
  closed: ["✓", "done"],
};
const SHOWN = 8;

export function createFeed({ onOpen }) {
  const list = $("#feed");
  const seen = new Set();
  let lastSignature = null; // nothing rendered yet

  list.addEventListener("click", (e) => {
    const item = e.target.closest("[data-ticket]");
    if (item) onOpen(Number(item.dataset.ticket), item);
  });
  list.addEventListener("keydown", (e) => {
    const item = e.target.closest("[data-ticket]");
    if (item && e.target === item && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      onOpen(Number(item.dataset.ticket), item);
    }
  });

  function itemHtml(item, isNew) {
    const [icon, tone] = ICONS[item.kind] || ["•", ""];
    const who = item.actor ? html` · ${item.actor}` : "";
    return html`<li class="${isNew ? "enter" : ""}" data-ticket="${item.ticket_id}" tabindex="0">
      <span class="icon ${tone}" aria-hidden="true">${icon}</span>
      <div class="body"><div class="line"><strong>${item.code}</strong> ${item.text}</div>
        <div class="time">${raw(agoHtml(item.created_at))}${raw(who)} · ${item.summary}</div></div></li>`;
  }

  return {
    render(items) {
      const shown = items.slice(0, SHOWN);
      const signature = shown.map((i) => i.id).join("|");
      if (signature === lastSignature) return;
      const animate = lastSignature !== null;
      lastSignature = signature;
      list.innerHTML = shown.length
        ? shown.map((item) => itemHtml(item, animate && !seen.has(item.id))).join("")
        : '<li class="feed-empty">No activity yet.</li>';
      shown.forEach((item) => seen.add(item.id));
      fillTimers(list);
    },
  };
}
