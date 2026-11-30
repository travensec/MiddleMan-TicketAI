// Ticket table rows shared by the Ticket Dashboard and the Archived view.

import { html, raw } from "../core/dom.js";
import { priorityBadge, statusPill, warningMarker } from "../core/badges.js";
import { capitalize, fillTimers, formatDate, formatTime, waitingHtml } from "../core/format.js";
import { isFinished } from "../core/statuses.js";

const unassigned = '<span class="unknown">Unassigned</span>';

function timeCell(iso, { waitingSince = null } = {}) {
  return html`<td class="cell-time"><span>${formatTime(iso)}</span><span class="sub">${formatDate(iso)}</span>
    ${raw(waitingSince ? waitingHtml(waitingSince) : "")}</td>`;
}

function commonCells(t, meta) {
  return html`
    <td><span class="cell-code">${t.code}${raw(t.live ? '<span class="live-dot" title="Live activity"></span>' : "")}</span></td>
    <td class="cell-person"><span class="name">${t.requester_name}</span><span class="sub">${t.requester_department}</span></td>
    <td class="cell-issue"><div class="title" title="${t.summary}">${t.summary}</div>
      <div class="excerpt" title="${t.description_excerpt}">${t.description_excerpt}</div></td>
    <td>${capitalize(t.category)}</td>
    <td><span class="cell-prio">${raw(priorityBadge(t.priority, meta.priorities))}${raw(warningMarker(t))}</span></td>`;
}

/** Assigned tech, or a one-click Claim button for open, unassigned tickets. */
function assigneeCell(t) {
  if (t.technician_name) return html`<td class="nowrap">${t.technician_name}</td>`;
  return isFinished(t.status) ? `<td>${unassigned}</td>`
    : html`<td><button class="btn small primary" type="button" data-claim="${t.id}">Claim</button></td>`;
}

export function activeRowHtml(t, meta, selected) {
  return html`<tr data-id="${t.id}" tabindex="0" class="${selected ? "selected" : ""}">
    ${raw(commonCells(t, meta))}<td>${raw(statusPill(t.status))}</td>${raw(assigneeCell(t))}
    ${raw(timeCell(t.updated_at, { waitingSince: isFinished(t.status) ? null : t.created_at }))}</tr>`;
}

export function archivedRowHtml(t, meta, selected) {
  return html`<tr data-id="${t.id}" tabindex="0" class="${selected ? "selected" : ""}">
    ${raw(commonCells(t, meta))}<td class="cell-issue cell-resolution"><div class="excerpt" title="${t.resolution_summary || ""}">
      ${t.resolution_summary || ""}</div></td>
    <td class="nowrap">${t.technician_name ? t.technician_name : raw(unassigned)}</td>
    ${raw(timeCell(t.closed_at || t.updated_at))}</tr>`;
}

/**
 * Wire row clicks, Enter/Space, and Claim buttons on a <tbody>.
 * Rendering is skipped when nothing changed, so polling never makes the table flicker.
 */
export function bindTable(tbody, { onOpen, onClaim }) {
  let lastMarkup = "";
  tbody.addEventListener("click", (e) => {
    const claim = e.target.closest("[data-claim]");
    if (claim) { e.stopPropagation(); onClaim(Number(claim.dataset.claim), claim); return; }
    const row = e.target.closest("tr[data-id]");
    if (row) onOpen(Number(row.dataset.id), row);
  });
  tbody.addEventListener("keydown", (e) => {
    const row = e.target.closest("tr[data-id]");
    if (row && e.target === row && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      onOpen(Number(row.dataset.id), row);
    }
  });
  return {
    render(markup) {
      if (markup !== lastMarkup) { lastMarkup = markup; tbody.innerHTML = markup; fillTimers(tbody); }
    },
    select(id) {
      tbody.querySelectorAll("tr[data-id]").forEach((r) => r.classList.toggle("selected", Number(r.dataset.id) === id));
    },
  };
}
