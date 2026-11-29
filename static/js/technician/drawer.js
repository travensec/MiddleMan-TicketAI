// Ticket detail drawer: the structured technician handoff and every ticket action.
// Panels re-render in place, so polling never disturbs what a technician is typing.

import { api } from "../core/api.js";
import { $, escapeHtml, html, raw, setHtml, throttle } from "../core/dom.js";
import { closeLegend, legendButton, priorityBadge, statusPill, warningMarker } from "../core/badges.js";
import { capitalize, formatDuration, formatStamp } from "../core/format.js";
import { isFinished } from "../core/statuses.js";
import { syncMessages, typingHtml } from "../core/messages.js";
import { toast } from "../core/toast.js";
import { initPanels, openPanel } from "./panels.js";
import { askForResolution } from "./resolve-dialog.js";

const unknown = '<span class="unknown">Unknown</span>';
const list = (items) => (items?.length ? `<ul>${items.map((i) => html`<li>${i}</li>`).join("")}</ul>` : unknown);
const fact = (value) => (value ? escapeHtml(value) : unknown);

export function createDrawer({ meta, actingTechnician, onChanged }) {
  const drawer = $("#drawer");
  const typingEl = $("#d-typing"); // kept inside the transcript, after the newest message
  const backdrop = $("#backdrop");
  const panel = (name) => drawer.querySelector(`[data-panel="${name}"]`);
  const content = (name) => panel(name).querySelector("[data-content]");
  const badge = (name, text) => {
    const el = panel(name).querySelector("[data-badge]");
    if (el.textContent !== text) el.textContent = text;
  };
  let ticket = null;
  let busy = false;
  let serverResolution = null;
  let opener = null;   // element to return focus to when the drawer closes
  // Bumped by every action and ticket switch; a refresh that started earlier is discarded.
  let version = 0;

  /** Replace a select's options only when they actually change, and never while it's in use. */
  function setOptions(select, markup, value) {
    if (document.activeElement === select) return;
    if (select.dataset.markup !== markup) { select.dataset.markup = markup; select.innerHTML = markup; }
    select.value = value;
  }

  let editingDetails = false;

  initPanels(drawer);
  drawer.querySelector(".legend-slot").innerHTML = legendButton();
  $("#a-priority").innerHTML = Object.keys(meta.priorities)
    .map((code) => html`<option value="${code}">${code}</option>`).join("");
  $("#a-assignee").innerHTML = `<option value="">Unassigned</option>` + meta.technicians
    .map((t) => html`<option value="${t.id}">${t.name} (${t.specialization})</option>`).join("");

  // ---------------------------------------------------------------- rendering

  function renderHead(t) {
    $("#d-code").textContent = t.code;
    $("#d-title").textContent = t.summary;
    setHtml($("#d-badges"), `${priorityBadge(t.priority, meta.priorities)} ${warningMarker(t)} ${statusPill(t.status)}`);
    const finished = isFinished(t.status);
    const waiting = $("#d-waiting");
    if (finished) {
      delete waiting.dataset.waitingSince;
      waiting.textContent = "";
    } else {
      waiting.dataset.waitingSince = t.created_at; // the page-wide ticker keeps this counting
      waiting.textContent = `Waiting ${formatDuration(t.created_at)}`;
    }
    $("#a-claim").hidden = !!t.technician_id || finished;
    setOptions($("#a-assignee"), $("#a-assignee").innerHTML, t.technician_id ?? "");
    $("#a-assignee").disabled = finished;
    setOptions($("#a-priority"), $("#a-priority").innerHTML, t.priority);
    $("#a-priority").disabled = t.status === "Closed";
    setOptions($("#a-status"), t.allowed_statuses.map((s) => html`<option>${s}</option>`).join(""), t.status);
    $("#a-status").disabled = t.allowed_statuses.length < 2;
  }

  function renderWarning(t) {
    const p = panel("warning");
    p.hidden = !t.early_warning;
    if (!t.early_warning) return;
    p.classList.toggle("acknowledged", t.early_warning_acknowledged);
    badge("warning", t.early_warning_acknowledged ? "· acknowledged" : "· needs attention");
    setContent("warning", html`<dl class="facts">
        <dt>Reason</dt><dd>${t.early_warning_reason}</dd>
        <dt>Raised</dt><dd>${formatStamp(t.early_warning_at)}</dd>
        <dt>Current status</dt><dd>${t.status}</dd></dl>
      ${raw(t.early_warning_acknowledged ? "" : '<div class="panel-actions"><button class="btn small" type="button" data-action="ack">Acknowledge</button></div>')}`);
  }

  function renderConversation(t) {
    const count = t.messages.filter((m) => m.sender_type !== "system").length; // status notices aren't messages
    badge("conversation", `· ${count} ${count === 1 ? "message" : "messages"}`);
    const transcript = $("#d-transcript");
    const atBottom = transcript.scrollHeight - transcript.scrollTop - transcript.clientHeight < 60;
    const added = syncMessages(transcript, t.messages, { viewer: "technician" });
    if (transcript.lastElementChild !== typingEl) transcript.appendChild(typingEl);
    const a = t.activity;
    const label = (a.requester_typing && `${a.requester_typing} is typing`)
      || (a.ai_responding && `${meta.agents[t.assigned_agent] || "The AI"} is replying`)
      || (a.technician_typing && `${a.technician_typing} is typing`) || "";
    const typingChanged = typingEl.dataset.label !== label;
    if (typingChanged) {
      typingEl.dataset.label = label;
      typingEl.innerHTML = label ? typingHtml(label) : "";
    }
    if ((added || typingChanged) && atBottom) transcript.scrollTop = transcript.scrollHeight;
    const closed = t.status === "Closed";
    $("#reply-text").disabled = $("#a-reply").disabled = closed;
  }

  function renderDetails(t) {
    badge("details", t.details_locked ? "· edited by a technician" : "· kept up to date by the AI");
    if (editingDetails) return; // never overwrite a form the technician is filling in
    const note = t.details_locked
      ? "A technician edited these details, so the AI no longer changes them."
      : "The AI fills these in from the conversation, including answers given to a technician.";
    const editButton = t.status === "Closed" ? "" : '<button class="btn small" type="button" data-action="edit-details">Edit</button>';
    setContent("details", html`<p class="details-note"><span>${note}</span><span class="spacer"></span>${raw(editButton)}</p>
      <dl class="facts">
      <dt>Requester</dt><dd>${t.requester_name} · ${t.requester_department} · ${t.requester_email}</dd>
      <dt>Original description</dt><dd>${t.original_description}</dd>
      <dt>Category</dt><dd>${capitalize(t.category)}${t.assigned_agent ? ` · ${meta.agents[t.assigned_agent]}` : ""}</dd>
      <dt>Operating system</dt><dd>${raw(fact(t.operating_system))}</dd>
      <dt>Device</dt><dd>${raw(fact(t.device_info))}</dd>
      <dt>Symptoms</dt><dd>${raw(list(t.symptoms))}</dd>
      <dt>Error messages</dt><dd>${raw(list(t.error_messages))}</dd>
      <dt>Business impact</dt><dd>${raw(fact(t.business_impact))}</dd>
      <dt>Escalation reason</dt><dd>${raw(fact(t.escalation_reason))}</dd>
      <dt>Opened</dt><dd>${formatStamp(t.created_at)}</dd></dl>`);
  }

  /** `values` refills the form after a failed save, so nothing typed is lost. */
  function showDetailsForm(values = ticket) {
    const t = values;
    editingDetails = true;
    delete content("details").dataset.markup; // the next render must replace the form
    const lines = (items) => (items || []).join("\n");
    content("details").innerHTML = html`<form class="details-form" data-details-form>
      <label for="e-os">Operating system</label><input id="e-os" name="operating_system" maxlength="100" value="${t.operating_system || ""}">
      <label for="e-device">Device</label><input id="e-device" name="device_info" maxlength="200" value="${t.device_info || ""}">
      <label for="e-symptoms">Symptoms</label><textarea id="e-symptoms" name="symptoms">${lines(t.symptoms)}</textarea>
      <span class="hint">One per line.</span>
      <label for="e-errors">Error messages</label><textarea id="e-errors" name="error_messages">${lines(t.error_messages)}</textarea>
      <span class="hint">One per line.</span>
      <label for="e-impact">Business impact</label><input id="e-impact" name="business_impact" maxlength="300" value="${t.business_impact || ""}">
      <div class="row"><button class="btn" type="button" data-action="cancel-details">Cancel</button>
        <button class="btn primary" type="submit">Save details</button></div></form>`;
    $("#e-os").focus();
  }

  async function saveDetails(form) {
    const data = new FormData(form);
    const text = (name) => String(data.get(name)).trim();
    const items = (name) => text(name).split("\n").map((s) => s.trim()).filter(Boolean);
    const values = { operating_system: text("operating_system"), device_info: text("device_info"),
      business_impact: text("business_impact"), symptoms: items("symptoms"), error_messages: items("error_messages") };
    editingDetails = false; // lets the saved ticket render in place of the form
    const saved = await act("/details", { method: "PUT", body: { ...me(), ...values },
      success: "Details saved. The AI will no longer change them." });
    if (!saved) showDetailsForm(values); // keep what they typed so they can fix it and retry
  }

  // A step counts as tried unless it's "not_attempted"; it didn't work when it's "not_resolved".
  const STEP_LABELS = { resolved: "Fixed it", partially_helped: "Partly helped" };
  function stepRow(s, i, closed) {
    const tried = s.outcome !== "not_attempted";
    const failed = s.outcome === "not_resolved";
    const off = closed ? "disabled" : "";
    const result = s.requester_result || STEP_LABELS[s.outcome] || "";
    return html`<tr><td>${i + 1}</td><td>${s.description}</td>
      <td>${result ? result : raw('<span class="unknown">Not reported</span>')}</td>
      <td class="check"><input type="checkbox" data-step="${s.id}" data-mark="tried" aria-label="Step ${i + 1} tried"
        ${raw(tried ? "checked" : "")} ${raw(off)}></td>
      <td class="check"><input type="checkbox" class="fail" data-step="${s.id}" data-mark="failed"
        aria-label="Step ${i + 1} didn't work" ${raw(failed ? "checked" : "")} ${raw(off)}></td></tr>`;
  }

  function renderDiagnosis(t) {
    const closed = t.status === "Closed";
    const steps = t.steps.length
      ? `<table class="steps-table"><thead><tr><th>#</th><th>Step</th><th>Requester-reported result</th>
          <th class="check">Tried</th><th class="check">Didn't work</th></tr></thead>
          <tbody>${t.steps.map((s, i) => stepRow(s, i, closed)).join("")}</tbody></table>`
      : '<span class="unknown">No troubleshooting steps yet.</span>';
    setContent("diagnosis", html`<dl class="facts">
      <dt>Summary</dt><dd>${raw(fact(t.diagnostic_summary))}</dd>
      <dt>Suspected causes</dt><dd>${raw(list(t.potential_causes))}</dd>
      <dt>Still unknown</dt><dd>${raw(list(t.missing_information))}</dd>
      <dt>Suggested next steps</dt><dd>${raw(list(t.recommended_next_steps))}</dd></dl>
      <h4 class="steps-heading">Troubleshooting steps${t.steps.length ? ` (${t.steps.length})` : ""}</h4>${raw(steps)}`);
  }

  /** Swap a panel's content only when it changed, so polling never resets scroll, focus, or checkboxes. */
  const setContent = (name, markup) => setHtml(content(name), markup);

  function renderNotes(t) {
    badge("notes", t.notes.length ? `· ${t.notes.length}` : "");
    setHtml($("#d-notes"), t.notes.map((n) => html`<div class="note"><span class="time">${formatStamp(n.created_at)}</span>
        <span class="author">${n.author}</span> ${n.text}</div>`).join(""));
    $("#note-text").disabled = $("#a-note").disabled = t.status === "Closed";
  }

  function renderHistory(t) {
    badge("history", `· ${t.events.length}`);
    setContent("history", t.events.slice().reverse().map((e) =>
      html`<li><span class="time">${formatStamp(e.created_at)}</span>${e.description}</li>`).join(""));
  }

  function renderResolution(t) {
    const field = $("#resolution-text");
    // Only overwrite the box when the server value changed and the technician isn't typing in it.
    if (t.resolution_summary !== serverResolution && document.activeElement !== field) field.value = t.resolution_summary || "";
    serverResolution = t.resolution_summary;
    badge("resolution", t.status === "Closed" ? "· closed" : t.status === "Resolved" ? "· resolved" : "· required to resolve");
    const closed = t.status === "Closed";
    field.disabled = $("#a-save-resolution").disabled = closed;
    $("#a-resolve").disabled = closed || t.status === "Resolved" || !t.allowed_statuses.includes("Resolved");
    $("#a-close").disabled = t.status !== "Resolved";
  }

  function render(t) {
    ticket = t;
    renderHead(t);
    renderWarning(t);
    renderConversation(t);
    renderDetails(t);
    renderDiagnosis(t);
    renderNotes(t);
    renderHistory(t);
    renderResolution(t);
  }

  // ---------------------------------------------------------------- actions

  /** Run one ticket action; the API returns the updated ticket, which is rendered in place. */
  async function act(path, { method = "POST", body, success } = {}) {
    const id = ticket?.id;
    if (!id || busy) return false;
    busy = true;
    version += 1;
    try {
      const updated = await api(`/api/tickets/${id}${path}`, { method, body });
      if (ticket?.id === id) render(updated);
      if (success) toast(success);
      onChanged();
      return true;
    } catch (err) {
      toast(err.message, { error: true });
      if (document.activeElement?.tagName === "SELECT") document.activeElement.blur();
      if (ticket?.id === id) render(ticket); // reset any control the server rejected
      return false;
    } finally {
      busy = false;
      version += 1;
    }
  }

  async function resolve() {
    const typed = $("#resolution-text").value.trim();
    const summary = typed || await askForResolution(ticket.resolution_summary || "");
    if (!summary) { render(ticket); return; }
    await act("", { method: "PATCH", body: { status: "Resolved", resolution_summary: summary }, success: "Ticket resolved." });
  }

  const me = () => ({ technician_id: actingTechnician() });
  $("#a-claim").addEventListener("click", () => act("/claim", { body: me(), success: "Ticket claimed." }));
  $("#a-assignee").addEventListener("change", (e) => act("", { method: "PATCH",
    body: { technician_id: e.target.value ? Number(e.target.value) : null },
    success: e.target.value ? "Ticket assigned." : "Ticket unassigned and returned to the queue." }));
  $("#a-priority").addEventListener("change", (e) => act("", { method: "PATCH", body: { priority: e.target.value },
    success: "Priority updated." }));
  $("#a-status").addEventListener("change", (e) => (e.target.value === "Resolved"
    ? resolve()
    : act("", { method: "PATCH", body: { status: e.target.value }, success: "Status updated." })));
  $("#a-resolve").addEventListener("click", resolve);
  $("#a-close").addEventListener("click", () => act("", { method: "PATCH", body: { status: "Closed" }, success: "Ticket closed." }));
  $("#a-save-resolution").addEventListener("click", () => act("", { method: "PATCH",
    body: { resolution_summary: $("#resolution-text").value }, success: "Resolution saved." }));
  panel("warning").addEventListener("click", (e) => {
    if (e.target.closest('[data-action="ack"]')) act("/acknowledge-warning", { body: me(), success: "Warning acknowledged." });
  });

  panel("details").addEventListener("click", (e) => {
    if (e.target.closest('[data-action="edit-details"]')) showDetailsForm();
    if (e.target.closest('[data-action="cancel-details"]')) {
      editingDetails = false;
      delete content("details").dataset.markup;
      render(ticket);
    }
  });
  panel("details").addEventListener("submit", (e) => {
    e.preventDefault();
    saveDetails(e.target);
  });
  panel("diagnosis").addEventListener("change", (e) => {
    const box = e.target.closest("[data-step]");
    if (!box) return;
    const step = ticket.steps.find((s) => s.id === Number(box.dataset.step));
    let outcome;
    if (box.dataset.mark === "tried") outcome = box.checked ? "unknown" : "not_attempted";
    else outcome = box.checked ? "not_resolved" : "unknown";
    act(`/steps/${step.id}`, { method: "PATCH", body: { ...me(), outcome } }).then((saved) => {
      if (saved || !ticket) return;
      delete content("diagnosis").dataset.markup; // put the checkbox back the way the server has it
      render(ticket);
    });
  });

  $("#a-reply").addEventListener("click", async () => {
    const message = $("#reply-text").value.trim();
    if (message && await act("/messages", { body: { ...me(), message }, success: "Reply sent." })) $("#reply-text").value = "";
  });
  $("#a-note").addEventListener("click", async () => {
    const note = $("#note-text").value.trim();
    if (note && await act("/notes", { body: { ...me(), note }, success: "Note added." })) $("#note-text").value = "";
  });
  const heartbeat = throttle(() => {
    if (ticket && ticket.status !== "Closed") api(`/api/tickets/${ticket.id}/typing`, { method: "POST", body: me() }).catch(() => {});
  }, 3000);
  $("#reply-text").addEventListener("input", () => { if ($("#reply-text").value.trim()) heartbeat(); });

  // ---------------------------------------------------------------- open / close

  function close() {
    version += 1;
    ticket = null;
    drawer.classList.remove("open");
    backdrop.classList.remove("open");
    setTimeout(() => { if (!ticket) { drawer.hidden = true; backdrop.hidden = true; } }, 250);
    if (opener?.isConnected) opener.focus();
    opener = null;
    onChanged();
  }
  $("#d-close").addEventListener("click", close);
  backdrop.addEventListener("click", close);
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || closeLegend()) return; // first Escape closes the legend, the next the drawer
    if (ticket && !$("#resolve-dialog").open) close();
  });

  return {
    /** Open (or switch to) a ticket. `from` is the element to refocus when the drawer closes. */
    async open(id, from = null) {
      const requested = ++version;
      const detail = await api(`/api/tickets/${id}`);
      if (requested !== version) return; // a newer open or action superseded this one
      const switching = ticket?.id !== id;
      if (switching) {
        editingDetails = false;
        $("#reply-text").value = $("#note-text").value = "";
        serverResolution = null;
        $("#d-transcript").replaceChildren(typingEl);
        typingEl.dataset.label = "";
        typingEl.innerHTML = "";
        if (detail.early_warning && !detail.early_warning_acknowledged) openPanel(panel("warning"));
      }
      if (!ticket) opener = from || document.activeElement;
      drawer.hidden = backdrop.hidden = false;
      requestAnimationFrame(() => { drawer.classList.add("open"); backdrop.classList.add("open"); });
      render(detail);
      if (switching) {
        $("#d-body").scrollTop = 0;
        $("#d-transcript").scrollTop = $("#d-transcript").scrollHeight;
        $("#d-close").focus({ preventScroll: true });
      }
    },
    async refresh() {
      const id = ticket?.id;
      if (!id || busy) return;
      const started = version;
      const detail = await api(`/api/tickets/${id}`);
      if (started === version && ticket?.id === id) render(detail);
    },
    currentId: () => ticket?.id ?? null,
  };
}
