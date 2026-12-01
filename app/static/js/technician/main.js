// Technician portal: view routing (dashboard / archived), polling, claiming, and the ticket drawer.

import { api, loadMeta } from "../core/api.js";
import { $, $$, html, poll } from "../core/dom.js";
import { initLegend, legendButton } from "../core/badges.js";
import { startTimeTicker } from "../core/format.js";
import { initCopyButtons } from "../core/markdown.js";
import { renderModeBadge } from "../core/mode-badge.js";
import { initMobileNav } from "../core/nav.js";
import { createSidebar } from "../core/sidebar.js";
import { initStatuses } from "../core/statuses.js";
import { storage } from "../core/storage.js";
import { toast } from "../core/toast.js";
import { createArchive } from "./archived.js";
import { createDashboard } from "./dashboard.js";
import { createDrawer } from "./drawer.js";
import { createFeed } from "./feed.js";

const VIEWS = ["dashboard", "archived"];
let dashboard, feed, archive, drawer, sidebar;
let listRequest = 0; // only the newest list refresh may render

const actingTechnician = () => Number($("#tech-select").value);
const currentView = () => (VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "dashboard");

function showView() {
  const view = currentView();
  $$("[data-view]").forEach((el) => { el.hidden = el.dataset.view !== view; });
  $$("[data-view-link]").forEach((el) => el.classList.toggle("active", el.dataset.viewLink === view));
  sidebar.setActive({ view });
  refreshLists().catch((err) => toast(err.message, { error: true }));
}

async function refreshLists() {
  const request = ++listRequest;
  const wantFeed = currentView() === "dashboard";
  const [tickets, stats, activity] = await Promise.all([
    api("/api/tickets"), api("/api/dashboard"), wantFeed ? api("/api/feed") : null]);
  if (request !== listRequest) return; // a newer refresh already rendered
  const open = tickets.filter((t) => t.status !== "Closed");
  dashboard.update(open, stats);
  archive.update(tickets.filter((t) => t.status === "Closed"));
  dashboard.select(drawer.currentId());
  archive.select(drawer.currentId());
  if (activity) feed.render(activity);
}

/** One-click claim from a dashboard row. */
async function claim(id, button) {
  button.disabled = true;
  try {
    await api(`/api/tickets/${id}/claim`, { method: "POST", body: { technician_id: actingTechnician() } });
    toast("Ticket claimed.");
    await refreshLists();
  } catch (err) {
    button.disabled = false;
    toast(err.message, { error: true });
  }
}

async function openTicket(id, from) {
  try {
    await drawer.open(id, from);
    dashboard.select(id);
    archive.select(id);
  } catch (err) {
    toast(err.message, { error: true });
  }
}

function setupTechnicianSelect(technicians) {
  const select = $("#tech-select");
  select.innerHTML = technicians.map((t) => html`<option value="${t.id}">${t.name} (${t.specialization})</option>`).join("");
  const saved = storage.get("technician_id");
  if (saved && technicians.some((t) => String(t.id) === saved)) select.value = saved;
  select.addEventListener("change", () => {
    storage.set("technician_id", select.value);
    refreshLists().catch(() => {});
  });
}

/** First visit only: explain that this staff-only area is open for the demo. */
function showDemoNotice() {
  if (storage.get("demo_notice_seen")) return;
  const dialog = $("#demo-notice");
  dialog.addEventListener("close", () => storage.set("demo_notice_seen", "1"), { once: true });
  dialog.showModal();
}

async function init() {
  initMobileNav();
  initCopyButtons();
  let meta;
  try {
    meta = await loadMeta();
  } catch (err) {
    toast(err.message, { error: true });
    return;
  }
  initStatuses(meta);
  renderModeBadge($("#mode-badge"), meta.ai_mode);
  setupTechnicianSelect(meta.technicians);
  initLegend(meta.priorities);
  $$("#view-dashboard .legend-slot, #view-archived .legend-slot").forEach((el) => { el.innerHTML = legendButton(); });
  startTimeTicker();

  sidebar = createSidebar({});
  sidebar.refresh();
  dashboard = createDashboard({ meta, onOpen: openTicket, onClaim: claim, actingTechnician });
  feed = createFeed({ onOpen: openTicket });
  archive = createArchive({ meta, onOpen: openTicket });
  drawer = createDrawer({ meta, actingTechnician, onChanged: () => refreshLists().catch(() => {}) });

  window.addEventListener("hashchange", showView);
  showView();
  showDemoNotice();
  poll(refreshLists, 4000);
  poll(() => drawer.refresh(), 2000); // fast while a ticket is open: typing and new messages feel live
  poll(() => sidebar.refresh(), 15000);
}

init();
