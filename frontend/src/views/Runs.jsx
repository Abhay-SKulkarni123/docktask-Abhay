import { useEffect, useState } from "react";
import StatusDot from "../components/StatusDot.jsx";
import { listRuns } from "../api.js";

export default function Runs({ onOpenRun }) {
  const [runs, setRuns] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const data = await listRuns();
        if (!cancelled) setRuns(data);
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
      <section className="section-heading">
        <div>
          <h2>Runs</h2>
          <p>Every analysis workflow, newest last.</p>
        </div>
      </section>

      {error && <div className="inline-error">{error}</div>}

      {loaded && runs.length === 0 && !error && (
        <div className="empty-activity">
          <div className="empty-icon">▤</div>

          <div>
            <h3>No runs yet</h3>
            <p>Upload documents to start your first analysis run.</p>
          </div>
        </div>
      )}

      {runs.length > 0 && (
        <div className="run-table">
          <div className="run-table-head">
            <span>Run</span>
            <span>Status</span>
            <span>Stage</span>
            <span>Review</span>
            <span>Created</span>
            <span />
          </div>

          {[...runs].reverse().map((run) => (
            <button
              key={run.id}
              type="button"
              className="run-table-row"
              onClick={() => onOpenRun(run.id)}
            >
              <span className="run-cell-id">{run.id.slice(0, 8)}…</span>

              <span className="run-cell-status">
                <StatusDot status={run.status} />
                {run.status}
              </span>

              <span>{run.current_stage}</span>

              <span>{run.review_status}</span>

              <span className="run-cell-date">
                {run.created_at ? new Date(run.created_at).toLocaleString() : "—"}
              </span>

              <span className="run-row-arrow">→</span>
            </button>
          ))}
        </div>
      )}
    </>
  );
}
