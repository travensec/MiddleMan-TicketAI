// Renders the open conversation: header, messages, typing indicator, and the
// auto-close countdown. Rendering is incremental, so updates never flash.

import { $ } from "../core/dom.js";
import { statusPill } from "../core/badges.js";
import { isAiActive, isFinished } from "../core/statuses.js";
import { appendPending, syncMessages, typingHtml } from "../core/messages.js";

const SLOW_REPLY_SECONDS = 10; // after this, the timer says the reply is taking longer than usual

const RING_LENGTH = 2 * Math.PI * 8; // circumference of the countdown ring (r = 8)

export function createConversation({ agents, autoCloseSeconds, onCountdownDone }) {
  const messagesEl = $("#messages");
  const typingEl = $("#typing");
  const scroller = $("#chat-scroll");
  const countdownEl = $("#countdown");
  const ring = countdownEl.querySelector(".progress");
  ring.style.strokeDasharray = RING_LENGTH;
  let countdownTimer = null;
  let firedFor = null; // the auto_close_at whose countdown already ran out
  let typingLabel = "";
  let waitTimer = null; // the "how long has the AI been working" counter beside the typing indicator

  const nearBottom = () => scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 120;
  const scrollToBottom = () => requestAnimationFrame(() => { scroller.scrollTop = scroller.scrollHeight; });

  function renderHeader(ticket) {
    $("#chat-header").hidden = !ticket;
    $("#welcome").hidden = !!ticket;
    if (!ticket) return;
    $("#ticket-code").textContent = ticket.code;
    $("#ticket-status").innerHTML = statusPill(ticket.status);
    const handler = ticket.technician_name ? `${ticket.technician_name} (IT)` : agents[ticket.assigned_agent] || "";
    $("#ticket-summary").textContent = handler ? `${ticket.summary} · ${handler}` : ticket.summary;
    $("#btn-resolved").hidden = isFinished(ticket.status) || ticket.status === "Open";
    $("#btn-escalate").hidden = !isAiActive(ticket.status);
  }

  function setTyping(label) {
    if (label === typingLabel) return; // unchanged: don't restart the animation
    const stick = nearBottom();
    typingLabel = label;
    typingEl.innerHTML = label ? typingHtml(label) : "";
    if (!label) stopWaitTimer();
    if (stick) scrollToBottom();
  }

  /** Counts up beside the typing indicator, so a slow reply never looks stuck. */
  function startWaitTimer() {
    stopWaitTimer();
    const started = Date.now();
    const tick = () => {
      const el = typingEl.querySelector(".typing");
      if (!el) return;
      let time = el.querySelector(".typing-time");
      if (!time) {
        time = document.createElement("span");
        time.className = "typing-time";
        el.append(time);
      }
      const seconds = Math.floor((Date.now() - started) / 1000);
      time.textContent = seconds >= SLOW_REPLY_SECONDS ? `${seconds}s · taking a little longer than usual` : `${seconds}s`;
    };
    tick();
    waitTimer = setInterval(tick, 1000);
  }

  function stopWaitTimer() {
    clearInterval(waitTimer);
    waitTimer = null;
  }

  function renderCountdown(ticket) {
    clearInterval(countdownTimer);
    const closesAt = ticket?.status === "Resolved" && ticket.auto_close_at ? new Date(ticket.auto_close_at) : null;
    countdownEl.hidden = !closesAt;
    if (!closesAt) return;
    const tick = () => {
      const left = Math.max(0, Math.ceil((closesAt - Date.now()) / 1000));
      $("#countdown-text").textContent = left > 0
        ? `This ticket closes in ${left}s. Type a message to keep it open.`
        : "Closing ticket...";
      ring.style.strokeDashoffset = RING_LENGTH * (1 - left / autoCloseSeconds);
      if (left === 0) {
        clearInterval(countdownTimer);
        if (firedFor !== ticket.auto_close_at) { firedFor = ticket.auto_close_at; onCountdownDone(); }
      }
    };
    tick();
    countdownTimer = setInterval(tick, 1000);
  }

  return {
    /** Render a ticket (or the welcome screen for null). `pendingLabel` shows while waiting on the server. */
    render(ticket, { pendingLabel = "" } = {}) {
      renderHeader(ticket);
      renderCountdown(ticket);
      if (!ticket) {
        messagesEl.innerHTML = "";
        setTyping("");
        return;
      }
      const stick = nearBottom();
      const added = syncMessages(messagesEl, ticket.messages, { viewer: "requester" });
      const activity = ticket.activity || {};
      setTyping(pendingLabel
        || (activity.technician_typing && `${activity.technician_typing} (IT) is typing`)
        || (activity.ai_responding && `${agents[ticket.assigned_agent] || "MiddleMan"} is typing`)
        || "");
      if (added && stick) scrollToBottom();
    },
    /** Show the requester's message instantly, before the server responds. */
    showPending(text, label, { timed = false } = {}) {
      $("#welcome").hidden = true;
      appendPending(messagesEl, text);
      setTyping(label);
      if (timed && label) startWaitTimer();
      scrollToBottom();
    },
    clearPending() {
      messagesEl.querySelectorAll(".msg.pending").forEach((el) => el.remove());
      setTyping("");
    },
    jumpToBottom: scrollToBottom,
  };
}
