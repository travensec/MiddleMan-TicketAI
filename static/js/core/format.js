// Date, time, and text formatting.

const timeFmt = new Intl.DateTimeFormat([], { hour: "numeric", minute: "2-digit" });
const dateFmt = new Intl.DateTimeFormat([], { month: "short", day: "numeric", year: "numeric" });

export function formatTime(iso) {
  return iso ? timeFmt.format(new Date(iso)) : "";
}

/** "Nov 29, 2026". */
export function formatDate(iso) {
  return iso ? dateFmt.format(new Date(iso)) : "";
}

/** "3:42 PM" today, otherwise "Nov 28 · 3:42 PM". */
export function formatStamp(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toDateString() === new Date().toDateString() ? formatTime(iso) : `${formatDate(iso)} · ${formatTime(iso)}`;
}

/** "just now", "5m", "2h", "3d". */
export function timeAgo(iso) {
  if (!iso) return "";
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 45) return "just now";
  if (seconds < 3600) return `${Math.round(seconds / 60)}m`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)}h`;
  return `${Math.round(seconds / 86400)}d`;
}

/** Elapsed time with seconds: "45s", "12m 05s", "2h 14m 05s", "3d 4h 12m 05s". */
export function formatDuration(fromIso) {
  const total = Math.max(0, Math.floor((Date.now() - new Date(fromIso).getTime()) / 1000));
  const d = Math.floor(total / 86400), h = Math.floor((total % 86400) / 3600);
  const m = Math.floor((total % 3600) / 60), s = String(total % 60).padStart(2, "0");
  if (d) return `${d}d ${h}h ${m}m ${s}s`;
  if (h) return `${h}h ${m}m ${s}s`;
  if (m) return `${m}m ${s}s`;
  return `${total % 60}s`;
}

/**
 * Markup for a live "Waiting 12m" counter. The text is filled in by fillTimers(), so the
 * markup itself never changes over time and polling can tell when nothing really changed.
 */
export const waitingHtml = (sinceIso) => `<span class="waiting" data-waiting-since="${sinceIso}"></span>`;

/** Markup for a live "5m ago" label, filled in by fillTimers() for the same reason. */
export const agoHtml = (iso) => `<span data-ago="${iso}"></span>`;

/** Write the current elapsed time into every live counter and "ago" label under `root`. */
export function fillTimers(root = document) {
  for (const el of root.querySelectorAll("[data-waiting-since]")) {
    el.textContent = `Waiting ${formatDuration(el.dataset.waitingSince)}`;
  }
  for (const el of root.querySelectorAll("[data-ago]")) el.textContent = timeAgo(el.dataset.ago);
}

let ticker = null;
/** Keep every live time label on the page current, once a second, without re-rendering anything. */
export function startTimeTicker() {
  ticker ??= setInterval(() => fillTimers(), 1000);
}

export const capitalize = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");
export const slug = (s) => String(s).replace(/\s+/g, "-");
