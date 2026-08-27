import { useEffect, useState } from "react";
import { listRuns } from "../api.js";
import { filterSessionRuns } from "../session.js";

export default function Runs({ onOpenRun, onStartAnalysis }) {
  const [runs, setRuns] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const data = await listRuns();
        if (!cancelled) setRuns(filterSessionRuns(data));
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoaded(true);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <div className="page-heading">
        <h1>Analyses</h1>
        <p>Every analysis run you've created, with its current state.</p>
      </div>

      {error && (
        <div className="banner banner-danger">
          <span className="banner-icon">!</span>
          <span>{error}</span>
        </div>
      )}

      {loaded && runs.length === 0 && !error && (
        <div className="empty">
          <div className="empty-icon">▤</div>
          <h3>No analyses yet</h3>
          <p>
            Upload documents to start your first analysis run. Each run extracts
            evidence, surfaces findings, and detects conflicts.
          </p>
          {onStartAnalysis && (
            <button className="btn btn-primary" onClick={onStartAnalysis}>
              Start an analysis
            </button>
          )}
        </div>
      )}

      {runs.length > 0 && (
        <div className="panel" style={{ padding: 0 }}>
          <div className="table-head" style={{ paddingTop: 16 }}>
            <span>Run</span>
            <span>Status</span>
            <span>Stage</span>
            <span style={{ textAlign: "right" }}>Created</span>
          </div>

          {[...runs].reverse().map((run) => (
            <button
              key={run.id}
              type="button"
              className="table-row"
              onClick={() => onOpenRun(run.id)}
            >
              <div className="table-cell-main">
                {labelRun(run)}
                <div className="table-cell-sub">{reviewLabel(run.review_status)}</div>
              </div>
              <div>
                <StatusBadge status={run.status} />
              </div>
              <div>
                <span style={{ fontSize: 13, color: "var(--ink-2)" }}>
                  {stageLabel(run.current_stage)}
                </span>
              </div>
              <div style={{ textAlign: "right" }}>
                <span style={{ fontSize: 12, color: "var(--ink-3)" }}>
                  {run.created_at
                    ? new Date(run.created_at).toLocaleDateString()
                    : "—"}
                </span>
              </div>
            </button>
          ))}
        </div>
      )}
    </>
  );
}

function labelRun(run) {
  return `Analysis #${String(run.id).split("-")[0]}`;
}

function reviewLabel(s) {
  const map = { pending: "Review pending", approved: "Approved", rejected: "Rejected" };
  return map[s] || "—";
}

function stageLabel(stage) {
  if (!stage) return "—";
  const map = {
    ingest: "Ingesting",
    extract: "Extracting",
    analyze: "Analyzing",
    review: "Awaiting review",
    commit: "Finalizing",
    complete: "Complete",
  };
  return map[stage] || stage;
}

function StatusBadge({ status }) {
  const map = {
    completed: ["badge-success", "Complete"],
    running: ["badge-active", "Running"],
    pending: ["badge-neutral", "Pending"],
    paused: ["badge-watch", "In review"],
    failed: ["badge-danger", "Failed"],
  };
  const [cls, label] = map[status] || ["badge-neutral", status];
  return (
    <span className={`badge ${cls}`}>
      <span className="dot" />
      {label}
    </span>
  );
}
