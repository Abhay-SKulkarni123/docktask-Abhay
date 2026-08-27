// Session-scoped analyses.
//
// SESSION_START represents the start of the present "browser tab session".
// It is recorded once per tab in sessionStorage so that it:
//   - persists across page reloads / view navigation within the SAME tab
//     (so runs created earlier in the tab are not wiped on a reload), and
//   - resets when the tab is closed or a new tab is opened (a fresh session).
// Runs created at or after this timestamp are considered part of the present
// session and shown in the analyses list / overview.
const SESSION_STORAGE_KEY = "superdocs.session_start";

function loadSessionStart() {
  const stored = sessionStorage.getItem(SESSION_STORAGE_KEY);
  if (stored != null) {
    const parsed = Number(stored);
    if (!Number.isNaN(parsed)) return parsed;
  }
  const now = Date.now();
  sessionStorage.setItem(SESSION_STORAGE_KEY, String(now));
  return now;
}

// Captured once for the lifetime of this tab.
export const SESSION_START = loadSessionStart();

// Filter a list of runs (as returned by the API) down to those created during
// the present tab session.
export function filterSessionRuns(runs) {
  if (!Array.isArray(runs)) return [];
  return runs.filter((run) => {
    if (!run?.created_at) return false;
    const created = new Date(run.created_at).getTime();
    if (Number.isNaN(created)) return false;
    return created >= SESSION_START;
  });
}
