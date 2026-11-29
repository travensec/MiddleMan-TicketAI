// Small, safe Markdown renderer for chat messages.
//
// Everything is HTML-escaped FIRST, so neither users nor the AI can inject markup.
// Links written inside messages are shown as plain text on purpose: a link from a
// prompt-injected web page could be a phishing trap. Only verified citation
// sources (rendered separately) are clickable.

import { escapeHtml } from "./dom.js";

function inline(escaped) {
  return escaped
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, "$1 ($2)");
}

function renderBlocks(text) {
  let out = "";
  let list = null;
  let paragraph = [];
  const flushParagraph = () => {
    if (paragraph.length) { out += `<p>${inline(paragraph.join("<br>"))}</p>`; paragraph = []; }
  };
  const closeList = () => { if (list) { out += `</${list}>`; list = null; } };

  for (const line of escapeHtml(text).split("\n")) {
    const ordered = line.match(/^\s*(\d+)[.)]\s+(.*)$/);
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
    const heading = line.match(/^#{1,4}\s+(.*)$/);
    if (ordered || bullet) {
      flushParagraph();
      const type = ordered ? "ol" : "ul";
      if (list !== type) {
        closeList();
        // Keep numbering when a list is interrupted by a code block ("2." after a command).
        out += ordered && ordered[1] !== "1" ? `<ol start="${Number(ordered[1])}">` : `<${type}>`;
        list = type;
      }
      out += `<li>${inline(ordered ? ordered[2] : bullet[1])}</li>`;
    } else if (heading) {
      flushParagraph(); closeList();
      out += `<h4>${inline(heading[1])}</h4>`;
    } else if (!line.trim()) {
      flushParagraph(); closeList();
    } else {
      closeList();
      paragraph.push(line);
    }
  }
  flushParagraph(); closeList();
  return out;
}

export function renderMarkdown(source) {
  return String(source ?? "").split(/```[^\n]*\n?/).map((part, i) => (i % 2 === 1
    ? `<pre><button class="copy-btn" type="button">Copy</button><code>${escapeHtml(part.replace(/\n$/, ""))}</code></pre>`
    : renderBlocks(part))).join("");
}

/** Enable the Copy button on every rendered code block (call once per page). */
export function initCopyButtons() {
  document.addEventListener("click", async (event) => {
    const button = event.target.closest(".copy-btn");
    if (!button) return;
    try {
      await navigator.clipboard.writeText(button.parentElement.querySelector("code").innerText);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Copy failed";
    }
    setTimeout(() => { button.textContent = "Copy"; }, 1500);
  });
}
