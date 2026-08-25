const API_URL = "http://127.0.0.1:8000";

async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, options);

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

export function getRun(runId) {
  return request(`/runs/${runId}`);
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

// Deliverable
export function getDeliverable(runId) {
  return request(`/runs/${runId}/deliverable`);
}

export function generateDeliverable(runId) {
  return request(`/runs/${runId}/deliverable`, { method: "POST" });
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

export function getWatcherStatus(runId) {
  return request(`/runs/${runId}/watch`);
}