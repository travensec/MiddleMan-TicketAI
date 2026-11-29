// The left navigation, identical on every page: Employee Portal on top (new chat
// and this browser's tickets), IT Department below. Only the highlight changes.

import { api } from "./api.js";
import { $, html } from "./dom.js";
import { slug } from "./format.js";

const ICONS = {
  plus: '<path d="M12 5v14M5 12h14"/>',
  dashboard: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 10v10"/>',
  archive: '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9M10 13h4"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
};
const icon = (name, cls = "") =>
  `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">${ICONS[name]}</svg>`;

const IT_LINKS = [
  ["dashboard", "/tickets#dashboard", "Ticket Dashboard"],
  ["archived", "/tickets#archived", "Archived"],
];

/**
 * Render the sidebar into #sidebar.
 * `onOpenTicket(id)` / `onNewChat()` are given on the chat page; elsewhere the
 * same items simply navigate to it.
 */
export function createSidebar({ onOpenTicket = null, onNewChat = null } = {}) {
  const nav = $("#sidebar");
  nav.innerHTML = `
    <div class="nav-section">
      <div class="nav-label">Employee Portal</div>
      ${onNewChat ? `<button class="btn-new" type="button" data-new-chat>${icon("plus")}New chat</button>`
                  : `<a class="btn-new" href="/">${icon("plus")}New chat</a>`}
      <div class="nav-sublabel">Your tickets</div>
    </div>
    <div class="history" data-history></div>
    <div class="nav-section it-section">
      <div class="nav-label">IT Department</div>
      ${IT_LINKS.map(([key, href, label]) => `<a class="nav-item" href="${href}" data-nav="${key}">
        ${icon(key === "archived" ? "archive" : key)}${label}${icon("lock", "lock")}</a>`).join("")}
    </div>`;

  const list = nav.querySelector("[data-history]");
  let activeId = null;
  let knownIds = new Set();
  let lastMarkup = "";

  nav.querySelector("[data-new-chat]")?.addEventListener("click", () => onNewChat());
  list.addEventListener("click", (e) => {
    const item = e.target.closest("[data-ticket]");
    if (!item) return;
    if (onOpenTicket) onOpenTicket(Number(item.dataset.ticket));
    else location.href = `/?ticket=${item.dataset.ticket}`;
  });

  function renderHistory(tickets) {
    const markup = tickets.length
      ? tickets.map((t) => html`<button class="history-item ${t.id === activeId ? "active" : ""}" type="button"
          data-ticket="${t.id}"><span class="status-dot s-${slug(t.status)}" title="${t.status}"></span>
          <span class="text"><span class="title">${t.summary}</span><span class="meta">${t.code} · ${t.status}</span></span>
        </button>`).join("")
      : `<div class="history-empty">No tickets yet.</div>`;
    if (markup !== lastMarkup) { lastMarkup = markup; list.innerHTML = markup; } // no needless repaint
  }

  let tickets = [];
  return {
    async refresh() {
      try { tickets = await api("/api/my-tickets"); } catch { return; }
      knownIds = new Set(tickets.map((t) => t.id));
      renderHistory(tickets);
    },
    /** Highlight the open ticket (chat page) or an IT view ("dashboard", "archived"). */
    setActive({ ticketId = null, view = null } = {}) {
      activeId = ticketId;
      renderHistory(tickets);
      nav.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("active", a.dataset.nav === view));
    },
    ids: () => new Set(knownIds),
  };
}
