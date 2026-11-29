// Ticket status groups, taken from /api/meta so the UI never redefines business rules.

let groups = { ai_active: [], with_human: [], finished: [] };

export function initStatuses(meta) { groups = meta.status_groups; }

export const isAiActive = (status) => groups.ai_active.includes(status);   // the AI is handling it
export const isWithHuman = (status) => groups.with_human.includes(status); // a technician owns it
export const isFinished = (status) => groups.finished.includes(status);    // Resolved or Closed
