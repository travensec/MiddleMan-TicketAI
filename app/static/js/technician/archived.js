// Archived view: closed tickets, kept out of the dashboard so it stays focused on open work.

import { $ } from "../core/dom.js";
import { archivedRowHtml, bindTable } from "./ticket-table.js";

export function createArchive({ meta, onOpen }) {
  let tickets = [];
  let selectedId = null;
  const table = bindTable($("#archived-rows"), { onOpen, onClaim: () => {} });
  $("#archive-search").addEventListener("input", render);

  function render() {
    const query = $("#archive-search").value.trim().toLowerCase();
    const rows = tickets
      .filter((t) => !query || [t.code, t.requester_name, t.summary, t.description_excerpt, t.resolution_summary]
        .some((v) => (v || "").toLowerCase().includes(query)))
      .sort((a, b) => (b.closed_at || "").localeCompare(a.closed_at || ""));
    table.render(rows.length ? rows.map((t) => archivedRowHtml(t, meta, t.id === selectedId)).join("")
      : `<tr class="empty-row"><td colspan="8">${tickets.length ? "No closed tickets match." : "No closed tickets yet."}</td></tr>`);
    $("#archived-count").textContent = tickets.length || "";
  }

  return {
    update(closedTickets) { tickets = closedTickets; render(); },
    select(id) { selectedId = id; table.select(id); },
  };
}
