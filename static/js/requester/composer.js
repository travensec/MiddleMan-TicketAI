// The message composer: auto-growing input, ghost-text autocomplete, quick replies,
// Enter-to-send, and a typing heartbeat so technicians see live activity.

import { $, escapeHtml, html, throttle } from "../core/dom.js";
import { complete, PHRASES, STARTERS } from "./phrases.js";

const HUMAN_ICON = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
  <circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/></svg>`;

export function createComposer({ onSend, onRequestHuman, onTyping }) {
  const form = $("#composer");
  const input = $("#input");
  const ghost = $("#ghost");
  const ghostHint = $("#ghost-hint");
  const sendButton = $("#send");
  const repliesEl = $("#quick-replies");
  let suggestion = "";
  let quickReplies = [];
  let busy = false;
  const heartbeat = throttle(() => onTyping(), 3000);

  function autosize() {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 180)}px`;
  }

  function updateGhost() {
    const atEnd = input.selectionStart === input.value.length;
    suggestion = atEnd ? complete(input.value, [...quickReplies, ...PHRASES]) : "";
    ghost.innerHTML = suggestion
      ? `${escapeHtml(input.value)}<span class="hint">${escapeHtml(suggestion)}</span><span class="key">Tab</span>`
      : "";
    ghostHint.hidden = !suggestion;
    ghost.scrollTop = input.scrollTop;
  }

  function refresh() {
    autosize();
    updateGhost();
    sendButton.disabled = busy || input.disabled || !input.value.trim();
  }

  function acceptSuggestion() {
    if (!suggestion) return false;
    input.value += suggestion;
    input.setSelectionRange(input.value.length, input.value.length);
    refresh();
    return true;
  }

  function submit(text) {
    const message = text.trim();
    if (!message || busy) return;
    input.value = "";
    refresh();
    onSend(message);
  }

  input.addEventListener("input", () => { refresh(); if (input.value.trim()) heartbeat(); });
  input.addEventListener("click", updateGhost);
  input.addEventListener("scroll", () => { ghost.scrollTop = input.scrollTop; });
  input.addEventListener("keyup", (e) => { if (e.key.startsWith("Arrow")) updateGhost(); });
  input.addEventListener("keydown", (e) => {
    if ((e.key === "Tab" || e.key === "ArrowRight") && suggestion && !e.shiftKey) {
      if (acceptSuggestion()) e.preventDefault();
    } else if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      submit(input.value);
    }
  });
  form.addEventListener("submit", (e) => { e.preventDefault(); submit(input.value); });

  // Quick replies send immediately; the technician option is always last.
  repliesEl.addEventListener("click", (e) => {
    const chip = e.target.closest(".chip");
    if (!chip || busy) return;
    if (chip.dataset.human) onRequestHuman(input.value.trim());
    else submit(chip.dataset.text);
  });

  return {
    /** Show quick replies: "starters" (new chat), a list of suggestions, or nothing (null). */
    setQuickReplies(mode, suggestions = []) {
      quickReplies = mode === "starters" ? STARTERS : suggestions.slice(0, 3);
      const chips = mode === null ? [] : quickReplies.map((text) =>
        html`<button class="chip" type="button" data-text="${text}">${text}</button>`);
      if (mode !== null) {
        chips.push(`<button class="chip human" type="button" data-human="1">${HUMAN_ICON}Talk to a technician</button>`);
      }
      const markup = chips.join("");
      if (repliesEl.dataset.markup !== markup) { // avoid re-animating identical chips on every poll
        repliesEl.dataset.markup = markup;
        repliesEl.innerHTML = markup;
      }
      repliesEl.querySelectorAll(".chip").forEach((c) => { c.disabled = busy; });
      updateGhost();
    },
    setBusy(value) {
      busy = value;
      repliesEl.querySelectorAll(".chip").forEach((c) => { c.disabled = value; });
      refresh();
    },
    setMode({ disabled = false, placeholder }) {
      input.disabled = disabled;
      input.placeholder = placeholder;
      refresh();
    },
    restore(text) { input.value = text; refresh(); input.focus(); },
    focus: () => input.focus(),
  };
}
