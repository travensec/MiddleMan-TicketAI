// Ticket Dashboard view: live metrics, filters, and the table of active (not closed) tickets.

import { $, html } from "../core/dom.js";
import { capitalize } from "../core/format.js";
import { activeRowHtml, bindTable } from "./ticket-table.js";

const METRICS = [
  ["open", "Open tickets"], ["critical", "Critical (P1)", true], ["early_warnings", "Early warnings", true],
  ["escalated", "Waiting for a tech", true], ["in_progress", "In progress"], ["resolved", "Resolved & closed"],
];
const FILTER_IDS = ["search", "f-priority", "f-status", "f-category", "f-warning", "f-unassigned", "f-mine", "sort"];

export function createDashboard({ meta, onOpen, onClaim, actingTechnician }) {
  let tickets = [];
  let selectedId = null;
  let lastMetrics = "";
  const table = bindTable($("#ticket-rows"), { onOpen, onClaim });

  $("#f-priority").insertAdjacentHTML("beforeend", Object.keys(meta.priorities)
    .map((code) => html`<option value="${code}">${code}</option>`).join(""));
  $("#f-status").insertAdjacentHTML("beforeend", meta.statuses.filter((s) => s !== "Closed")
    .map((s) => html`<option>${s}</option>`).join(""));
  $("#f-category").insertAdjacentHTML("beforeend", meta.categories
    .map((c) => html`<option value="${c}">${capitalize(c)}</option>`).join(""));
  FILTER_IDS.forEach((id) => $(`#${id}`).addEventListener("input", renderTable));

  function visibleTickets() {
    const query = $("#search").value.trim().toLowerCase();
    const f = {
      priority: $("#f-priority").value, status: $("#f-status").value, category: $("#f-category").value,
      warning: $("#f-warning").checked, unassigned: $("#f-unassigned").checked, mine: $("#f-mine").checked,
    };
    const me = actingTechnician();
    const rank = (t) => meta.priorities[t.priority].rank;
    const sorters = {
      waiting: (a, b) => a.created_at.localeCompare(b.created_at),
      updated: (a, b) => b.updated_at.localeCompare(a.updated_at),
      created: (a, b) => b.id - a.id,
      priority: (a, b) => rank(a) - rank(b) || a.created_at.localeCompare(b.created_at),
    };
    return tickets
      .filter((t) => !query || [t.code, t.requester_name, t.summary, t.description_excerpt]
        .some((v) => (v || "").toLowerCase().includes(query)))
      .filter((t) => (!f.priority || t.priority === f.priority) && (!f.status || t.status === f.status)
        && (!f.category || t.category === f.category) && (!f.warning || t.early_warning)
        && (!f.unassigned || !t.technician_id) && (!f.mine || t.technician_id === me))
      .sort(sorters[$("#sort").value]);
  }

  function renderTable() {
    const rows = visibleTickets();
    table.render(rows.length ? rows.map((t) => activeRowHtml(t, meta, t.id === selectedId)).join("")
      : `<tr class="empty-row"><td colspan="8">${tickets.length
          ? "No tickets match these filters."
          : "No open tickets. Tickets you create in the Support chat appear here."}</td></tr>`);
  }

  function renderMetrics(stats) {
    const markup = METRICS.map(([key, label, alertWhenPositive]) =>
      html`<div class="metric ${alertWhenPositive && stats[key] > 0 ? "alert" : ""}">
        <div class="label">${label}</div><div class="value">${stats[key]}</div></div>`).join("");
    if (markup !== lastMetrics) { lastMetrics = markup; $("#metrics").innerHTML = markup; }
  }

  return {
    /** `activeTickets` excludes Closed ones; those live in the Archived view. */
    update(activeTickets, stats) {
      tickets = activeTickets;
      renderMetrics(stats);
      renderTable();
    },
    select(id) { selectedId = id; table.select(id); },
  };
}
