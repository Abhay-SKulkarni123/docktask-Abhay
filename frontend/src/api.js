// Use an explicit backend URL when provided (e.g. VITE_API_URL),
// otherwise fall back to the same-origin "/api" path served by the
// Vite dev-server proxy (see vite.config.js). This keeps browser
// requests same-origin, so no CORS is involved in development.
const API_URL = import.meta.env.VITE_API_URL || "/api";

function isNetworkError(err) {
  // A fetch failure before an HTTP response (TypeError: "Failed to fetch")
  // means the request never reached a working server — e.g. the backend is
  // down or unreachable. translateNetworkError turns this into a clear,
  // actionable message instead of a raw "Failed to fetch".
  return (
    err instanceof TypeError ||
    (err && typeof err.message === "string" && /fetch|network|failed to fetch/i.test(err.message))
  );
}

export function translateNetworkError(err) {
  if (isNetworkError(err)) {
    return "Unable to reach the analysis service. Make sure the backend is running on port 8000.";
  }
  return err && typeof err.message === "string" ? err.message : String(err);
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch (err) {
    throw new Error(translateNetworkError(err), { cause: err });
  }

  if (!response.ok) {
    let message = `Backend returned ${response.status}`;

    try {
      const data = await response.json();
      message = data.detail || message;
    } catch {
      // Keep the default message when the response isn't JSON.
    }

    throw new Error(message);
  }

  return response.json();
}

function jsonOptions(method, body) {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

// Health
export function checkHealth() {
  return request("/health");
}

// Runs
export function createRun() {
  return request("/runs", { method: "POST" });
}

export function listRuns() {
  return request("/runs");
}

export function getRunDetail(runId) {
  return request(`/runs/${runId}/detail`);
}

export function processRun(runId) {
  return request(`/runs/${runId}/process`, { method: "POST" });
}

export function approveRun(runId) {
  return request(`/runs/${runId}/approve`, { method: "POST" });
}

export function rejectRun(runId) {
  return request(`/runs/${runId}/reject`, { method: "POST" });
}

// Documents
export function uploadDocument(runId, file) {
  const formData = new FormData();
  formData.append("file", file);

  return request(`/runs/${runId}/documents`, {
    method: "POST",
    body: formData,
  });
}

// Evidence & conflicts
export function listEvidence(runId) {
  return request(`/runs/${runId}/evidence`);
}

export function listConflicts(runId) {
  return request(`/runs/${runId}/conflicts`);
}

export function detectConflicts(runId) {
  return request(`/runs/${runId}/conflicts`, { method: "POST" });
}

// Rules
export function listRules(runId) {
  return request(`/runs/${runId}/rules`);
}

export function createRule(runId, rule) {
  return request(`/runs/${runId}/rules`, jsonOptions("POST", rule));
}

export function evaluateRules(runId) {
  return request(`/runs/${runId}/rules/evaluate`, { method: "POST" });
}

// Findings
export function listFindings(runId) {
  return request(`/runs/${runId}/findings`);
}

export function generateFindings(runId) {
  return request(`/runs/${runId}/findings`, { method: "POST" });
}

export function resolveFinding(runId, findingId) {
  return request(`/runs/${runId}/findings/${findingId}/resolve`, {
    method: "POST",
  });
}

// Chat
export function askChat(runId, message, context) {
  return request(
    `/runs/${runId}/chat`,
    jsonOptions("POST", { message, context }),
  );
}

// Search & watcher
export function searchDocuments(runId, query, limit = 5) {
  return request(
    `/runs/${runId}/search`,
    jsonOptions("POST", { query, limit }),
  );
}

export function startWatcher(runId, watchDir) {
  return request(
    `/runs/${runId}/watch`,
    jsonOptions("POST", { watch_dir: watchDir }),
  );
}

export function stopWatcher(runId) {
  return request(`/runs/${runId}/watch/stop`, { method: "POST" });
}
