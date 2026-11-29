// HTTP client for the REST API: JSON in and out, readable errors.

import { storage } from "./storage.js";

export class ApiError extends Error {
  constructor(status, message, body) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

/** Anonymous per-browser ID, so each visitor sees only their own chats. */
export function visitorId() {
  let id = storage.get("visitor_id");
  if (!id) {
    id = crypto.randomUUID ? crypto.randomUUID()
      : Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    storage.set("visitor_id", id);
  }
  return id;
}

export async function api(path, { method = "GET", body } = {}) {
  const headers = { "X-Visitor-Id": visitorId() };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check that it is running.", null);
  }
  if (response.status === 204) return null;
  let data = null;
  try { data = await response.json(); } catch { /* empty or non-JSON body */ }
  if (!response.ok) {
    let message = data && data.detail;
    if (Array.isArray(message)) message = message.map((d) => d.msg.replace(/^Value error, /, "")).join(" ");
    throw new ApiError(response.status, message || `Request failed (${response.status}).`, data);
  }
  return data;
}

let metaPromise = null;
/** Reference data from /api/meta (employees, technicians, priority definitions...). Cached. */
export function loadMeta({ refresh = false } = {}) {
  if (!metaPromise || refresh) metaPromise = api("/api/meta");
  return metaPromise;
}
