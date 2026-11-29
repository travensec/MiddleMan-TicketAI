// Tiny DOM helpers.

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

/** Escape text for safe insertion into HTML. Every dynamic value goes through this. */
export function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ESCAPES[c]);
}

/** Tagged template: interpolated values are escaped unless wrapped with raw(). */
export function html(strings, ...values) {
  return strings.reduce((out, str, i) => {
    if (i === 0) return str;
    const value = values[i - 1];
    const text = value instanceof Raw ? value.html
      : Array.isArray(value) ? value.map((v) => (v instanceof Raw ? v.html : escapeHtml(v))).join("")
      : escapeHtml(value);
    return out + text + str;
  }, "");
}

class Raw { constructor(markup) { this.html = markup; } }
/** Mark trusted, already-escaped markup for html``. */
export const raw = (markup) => new Raw(markup);

/** Run fn at most once per `ms` (used for typing heartbeats). */
export function throttle(fn, ms) {
  let last = 0;
  let trailing = null;
  let latestArgs = [];
  return (...args) => {
    latestArgs = args;
    const wait = ms - (Date.now() - last);
    if (wait <= 0) {
      last = Date.now();
      fn(...args);
    } else if (!trailing) {
      // Calls inside the window aren't dropped: the latest one runs when the window ends.
      trailing = setTimeout(() => { trailing = null; last = Date.now(); fn(...latestArgs); }, wait);
    }
  };
}

/** Repeatedly call fn every `ms` while the page is visible. Returns a stop function. */
export function poll(fn, ms) {
  let stopped = false;
  let timer;
  const tick = async () => {
    if (stopped) return;
    if (!document.hidden) { try { await fn(); } catch { /* transient; next tick retries */ } }
    timer = setTimeout(tick, ms);
  };
  timer = setTimeout(tick, ms);
  return () => { stopped = true; clearTimeout(timer); };
}

/** Replace an element's markup only when it changed, so polling never resets hover, focus, or animations. */
export function setHtml(el, markup) {
  if (el.dataset.markup !== markup) { el.dataset.markup = markup; el.innerHTML = markup; }
}
