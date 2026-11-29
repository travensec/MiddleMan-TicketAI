// Visual vocabulary shared by both portals: priority badges, early-warning marker,
// status pills, and the priority legend.

import { escapeHtml, html, raw } from "./dom.js";
import { slug } from "./format.js";

const BAR_COUNT = 4;
const RANK_TO_BARS = { 1: 4, 2: 3, 3: 2, 4: 1 }; // P1 lights all four bars

/** Signal-bar badge, e.g. [▮▮▮▮] P1. The level name and meaning are in the tooltip and legend. */
export function priorityBadge(priority, priorities) {
  const info = priorities[priority];
  const lit = RANK_TO_BARS[info.rank];
  const bars = Array.from({ length: BAR_COUNT }, (_, i) => `<i class="${i < lit ? "on" : ""}"></i>`).join("");
  return html`<span class="prio prio-${priority}" title="${priority} ${info.label}: ${info.description}">
    <span class="bars" aria-hidden="true">${raw(bars)}</span>${priority}</span>`;
}

/** Red "!" next to the priority when a ticket has an early warning (grey once acknowledged). */
export function warningMarker(ticket) {
  if (!ticket.early_warning) return "";
  const acknowledged = ticket.early_warning_acknowledged;
  const title = `Early warning${acknowledged ? " (acknowledged)" : ""}: ${ticket.early_warning_reason || ""}`;
  return html`<span class="ew ${acknowledged ? "ack" : "pulse"}" title="${title}" role="img"
    aria-label="${title}">!</span>`;
}

export function statusPill(status) {
  return html`<span class="pill status-${slug(status)}">${status}</span>`;
}

/** A "?" button that toggles a popover explaining P1-P4. */
export function legendButton() {
  return `<span class="legend-wrap"><button class="legend-btn" type="button" data-legend
    aria-label="What do the priority levels mean?" aria-expanded="false">?</button></span>`;
}

let priorityDefinitions = null;
let openLegend = null; // { popover, button }

/**
 * Enable every legendButton() on the page. Call once with the /api/meta priorities.
 * The popover is attached to <body> with fixed positioning, so table and drawer
 * scroll containers can never clip it.
 */
export function initLegend(priorities) {
  priorityDefinitions = priorities;
  document.addEventListener("click", (event) => {
    if (event.target.closest(".legend")) return; // clicks inside the popover keep it open
    const button = event.target.closest("[data-legend]");
    const toggledOff = button && openLegend?.button === button;
    closeLegend();
    if (button && !toggledOff) showLegend(button);
  });
  window.addEventListener("resize", closeLegend);
  document.addEventListener("scroll", closeLegend, true);
}

function showLegend(button) {
  const popover = document.createElement("div");
  popover.className = "legend";
  popover.setAttribute("role", "dialog");
  popover.setAttribute("aria-label", "Priority levels");
  popover.innerHTML = legendHtml();
  document.body.appendChild(popover);
  const anchor = button.getBoundingClientRect();
  const width = popover.offsetWidth;
  popover.style.left = `${Math.max(8, Math.min(anchor.left + anchor.width / 2 - width / 2, innerWidth - width - 8))}px`;
  popover.style.top = `${anchor.bottom + 8}px`;
  button.setAttribute("aria-expanded", "true");
  openLegend = { popover, button };
}

/** Close the priority legend if it is open. Returns true if something was closed. */
export function closeLegend() {
  if (!openLegend) return false;
  openLegend.button.setAttribute("aria-expanded", "false");
  openLegend.popover.remove();
  openLegend = null;
  return true;
}

function legendHtml() {
  const rows = Object.entries(priorityDefinitions).map(([code, info]) =>
    `<dt>${priorityBadge(code, priorityDefinitions)}</dt><dd><strong>${escapeHtml(info.label)}.</strong>
     ${escapeHtml(info.description)}</dd>`).join("");
  return `<h4>Priority levels</h4><dl>${rows}</dl>
    <p class="legend-foot"><span class="ew">!</span> Early warning: IT is alerted automatically for P1 and P2.</p>`;
}
