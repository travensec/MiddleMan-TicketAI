// Requester (support chat) portal: wires the conversation, composer, and history together.

import { ApiError, api, loadMeta } from "../core/api.js";
import { $, poll } from "../core/dom.js";
import { initCopyButtons } from "../core/markdown.js";
import { renderModeBadge } from "../core/mode-badge.js";
import { initMobileNav } from "../core/nav.js";
import { createSidebar } from "../core/sidebar.js";
import { initStatuses, isWithHuman } from "../core/statuses.js";
import { storage } from "../core/storage.js";
import { createComposer } from "./composer.js";
import { createConversation } from "./conversation.js";

// `version` increases with every local change; a poll that started before a change
// is discarded when it returns, so stale data can never overwrite newer state.
const state = { meta: null, ticket: null, busy: false, version: 0 };
let conversation, composer, sidebar;

// ------------------------------------------------------------------ rendering

function showNotice(text, { error = false } = {}) {
  const notice = $("#notice");
  notice.textContent = text;
  notice.className = "notice" + (error ? " error" : "");
  notice.hidden = false;
}

const hideNotice = () => { $("#notice").hidden = true; };

function render({ pendingLabel = "" } = {}) {
  const t = state.ticket;
  conversation.render(t, { pendingLabel });
  sidebar.setActive({ ticketId: t?.id ?? null });

  if (!t) {
    composer.setQuickReplies("starters");
    composer.setMode({ placeholder: "Describe your issue..." });
  } else if (t.status === "Closed") {
    composer.setQuickReplies("starters"); // writing here starts a brand-new ticket
    composer.setMode({ placeholder: "Write a message to create a new ticket..." });
  } else if (isWithHuman(t.status)) {
    composer.setQuickReplies(null);
    composer.setMode({ placeholder: t.technician_name ? `Message ${t.technician_name}...` : "Add details for the IT technician..." });
  } else if (t.status === "Resolved") {
    composer.setQuickReplies(null);
    composer.setMode({ placeholder: "Anything else? Type it here..." });
  } else {
    composer.setQuickReplies(t.suggested_replies.length ? "suggestions" : null, t.suggested_replies);
    composer.setMode({ placeholder: "Reply to the assistant..." });
  }
}

function showTicket(ticket) {
  const statusChanged = state.ticket?.id === ticket.id && state.ticket.status !== ticket.status;
  state.version += 1;
  state.ticket = ticket;
  render();
  if (statusChanged) sidebar.refresh(); // keep "Your tickets" in step with the open chat
}

function renderUsage(usage) {
  $("#usage").hidden = !usage.enabled;
  $("#usage").textContent = `${usage.remaining} of ${usage.limit} AI replies left (per ${usage.window_hours}h)`;
}

// ------------------------------------------------------------------ actions

function waitingLabel({ isNew, requestHuman }) {
  if (requestHuman) return "Connecting you with IT";
  if (state.ticket && isWithHuman(state.ticket.status)) return "";
  if (isNew) return "Analyzing your request";
  return `${state.meta.agents[state.ticket?.assigned_agent] || "MiddleMan"} is typing`;
}

async function send(text, { requestHuman = false } = {}) {
  if (state.busy) return;
  if (state.ticket?.status === "Closed") newChat({ keepFocus: true }); // a closed ticket can't take new messages
  const isNew = !state.ticket;
  const knownIds = sidebar.ids(); // to find this chat's new ticket if the response is lost
  setBusy(true);
  hideNotice();
  composer.setQuickReplies(null);
  conversation.showPending(text, waitingLabel({ isNew, requestHuman }), { timed: !requestHuman });
  try {
    const data = isNew
      ? await api("/api/my-tickets", { method: "POST", body: {
          message: text, employee_id: Number($("#requester-select").value), request_human: requestHuman } })
      : await api(`/api/my-tickets/${state.ticket.id}/messages`, { method: "POST", body: { message: text } });
    showTicket(data.ticket);
    renderUsage(data.usage);
  } catch (err) {
    await handleSendError(err, text, isNew, knownIds);
  } finally {
    setBusy(false);
    sidebar.refresh();
  }
}

async function handleSendError(err, text, isNew, knownIds) {
  if (err instanceof ApiError && err.status === 503 && err.body?.ticket) {
    showTicket(err.body.ticket); // the AI failed or was busy, but the message was saved
    renderUsage(err.body.usage);
    showNotice(err.message || "The AI assistant is temporarily unavailable.", { error: true });
  } else if (err instanceof ApiError && (err.status >= 500 || err.status === 0) && !err.body) {
    // A gateway timeout: the server may still have saved and answered, so reload instead of retrying.
    conversation.clearPending();
    showNotice("The server took too long to respond. Check the latest reply before sending again.", { error: true });
    await reloadAfterTimeout(isNew, text, knownIds);
  } else {
    conversation.clearPending(); // nothing was saved: give the text back so it can be resent
    render();
    composer.restore(text);
    showNotice(err.message, { error: err.status !== 429 });
  }
}

async function reloadAfterTimeout(isNew, text, knownIds) {
  try {
    if (!isNew) return showTicket(await api(`/api/my-tickets/${state.ticket.id}`));
    const created = (await api("/api/my-tickets")).find((t) => !knownIds.has(t.id));
    if (created) return showTicket(await api(`/api/my-tickets/${created.id}`));
    render();
    composer.restore(text); // the ticket was never created, so the text can be sent again
  } catch { render(); }
}

async function requestHuman(typed) {
  if (state.busy) return;
  const words = state.meta.phrases.ask_for_technician;
  if (!state.ticket || state.ticket.status === "Closed") return send(typed || words, { requestHuman: true });
  await mutate(`/api/my-tickets/${state.ticket.id}/escalate`, words, "Connecting you with IT",
    { reason: "Requester asked for a technician." });
}

async function confirmFixed() {
  if (state.ticket) {
    await mutate(`/api/my-tickets/${state.ticket.id}/resolve`, state.meta.phrases.confirm_fixed, "Updating your ticket");
  }
}

/** A button action. The server posts `words` as the requester's message, so show it straight away. */
async function mutate(path, words, label, body) {
  setBusy(true);
  hideNotice();
  composer.setQuickReplies(null);
  conversation.showPending(words, label);
  try {
    const { ticket } = await api(path, { method: "POST", body });
    conversation.clearPending(); // the server's ticket is authoritative, even if it didn't post `words`
    showTicket(ticket);
  } catch (err) {
    conversation.clearPending();
    showNotice(err.message, { error: true });
    render();
  } finally {
    setBusy(false);
    sidebar.refresh();
  }
}

async function openTicket(id) {
  if (state.busy) return;
  const version = ++state.version;
  try {
    const ticket = await api(`/api/my-tickets/${id}`);
    if (version !== state.version) return; // another ticket was opened meanwhile
    hideNotice();
    showTicket(ticket);
    conversation.jumpToBottom();
  } catch (err) {
    showNotice(err.message, { error: true });
  }
}

function newChat({ keepFocus = false } = {}) {
  if (state.busy) return;
  state.version += 1;
  state.ticket = null;
  hideNotice();
  render();
  if (!keepFocus) composer.focus();
}

function setBusy(value) {
  state.busy = value;
  state.version += 1;
  composer.setBusy(value);
  for (const el of [$("#btn-resolved"), $("#btn-escalate"), $("[data-new-chat]")]) el.disabled = value;
}

// Picks up AI activity, technician replies, typing, and status changes made elsewhere.
async function refreshTicket() {
  if (!state.ticket || state.busy) return;
  const { version } = state;
  const fresh = await api(`/api/my-tickets/${state.ticket.id}`);
  if (version === state.version) showTicket(fresh);
}

function sendTypingHeartbeat() {
  const t = state.ticket;
  if (t && t.status !== "Closed") api(`/api/my-tickets/${t.id}/typing`, { method: "POST" }).catch(() => {});
}

function setupRequesterSelect() {
  const select = $("#requester-select");
  for (const e of state.meta.employees) select.add(new Option(`${e.name} (${e.department})`, e.id));
  const saved = storage.get("requester_id");
  if (saved && state.meta.employees.some((e) => String(e.id) === saved)) select.value = saved;
  select.addEventListener("change", () => storage.set("requester_id", select.value));
}

// ------------------------------------------------------------------ boot

async function init() {
  initMobileNav();
  initCopyButtons();
  try {
    state.meta = await loadMeta();
  } catch (err) {
    showNotice(err.message, { error: true });
    return;
  }
  initStatuses(state.meta);
  renderModeBadge($("#mode-badge"), state.meta.ai_mode);
  renderUsage(state.meta.visitor_usage);
  setupRequesterSelect();
  $("#input").maxLength = state.meta.max_message_chars;

  conversation = createConversation({
    agents: state.meta.agents, autoCloseSeconds: state.meta.auto_close_seconds,
    onCountdownDone: () => setTimeout(() => refreshTicket().catch(() => {}), 600),
  });
  composer = createComposer({ onSend: send, onRequestHuman: requestHuman, onTyping: sendTypingHeartbeat });
  sidebar = createSidebar({ onOpenTicket: openTicket, onNewChat: () => newChat() });

  $("#btn-escalate").addEventListener("click", () => requestHuman(""));
  $("#btn-resolved").addEventListener("click", confirmFixed);

  render();
  await sidebar.refresh();
  // A link from the Technician Portal sidebar can open a specific ticket: /?ticket=12
  const linked = Number(new URLSearchParams(location.search).get("ticket"));
  if (linked) { window.history.replaceState(null, "", "/"); await openTicket(linked); }
  poll(refreshTicket, 2500);
  poll(() => sidebar.refresh(), 15000);
}

init();
