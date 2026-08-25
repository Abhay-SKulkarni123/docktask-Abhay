import { useEffect, useState } from "react";
import StatusDot from "../components/StatusDot.jsx";
import { checkHealth, listRuns } from "../api.js";

function HealthCard({ label, value, status, error }) {
  return (
    <div className="health-card">
      <div className="health-card-top">
        <span>{label}</span>
        <StatusDot status={status} />
      </div>

      <strong>{value}</strong>

      {error && <p>{error}</p>}
    </div>
  );
}

export default function Overview({ onOpenRun, onStartUpload }) {
  const [health, setHealth] = useState(null);
  const [checking, setChecking] = useState(true);
  const [healthError, setHealthError] = useState(null);
  const [runs, setRuns] = useState([]);
  const [runsLoaded, setRunsLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const data = await checkHealth();
        if (!cancelled) {
          setHealth(data);
          setHealthError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setHealth(null);
          setHealthError(err.message);
        }
      } finally {
        if (!cancelled) setChecking(false);
      }

      try {
        const allRuns = await listRuns();
        if (!cancelled) {
          setRuns(allRuns);
          setRunsLoaded(true);
        }
      } catch {
        if (!cancelled) setRunsLoaded(true);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const backendConnected = health?.status === "ok";
  const databaseConnected = health?.database === "connected";
  const recentRuns = runs.slice(-5).reverse();

  return (
    <>
      <section className="welcome-section">
        <div>
          <div className="eyebrow">DOCUMENT INTELLIGENCE PLATFORM</div>

          <h1>Good morning.</h1>

          <p>Turn documents into structured insights with SuperDocs.</p>
        </div>

        <button className="secondary-button" type="button">
          View documentation
          <span>↗</span>
        </button>
      </section>

      <section className="hero-panel">
        <div className="hero-content">
          <div className="hero-badge">
            <span className="spark">✦</span>
            Agentic document workflow
          </div>

          <h2>
            From document to
            <br />
            <span>useful insight.</span>
          </h2>

          <p>
            Upload related documents and let SuperDocs extract, analyze,
            ground every claim in evidence, and prepare the review for you.
          </p>

          <button className="hero-button" type="button" onClick={onStartUpload}>
            <span className="upload-symbol">↑</span>
            Upload your first document
          </button>
        </div>

        <div className="hero-visual" aria-hidden="true">
          <div className="document-stack">
            <div className="document-back" />
            <div className="document-middle" />

            <div className="document-front">
              <div className="document-top-line" />
              <div className="document-title-line" />
              <div className="document-line long" />
              <div className="document-line medium" />
              <div className="document-line short" />

              <div className="document-analysis">
                <span>AI analysis</span>
                <div className="analysis-bars">
                  <i />
                  <i />
                  <i />
                </div>
              </div>
            </div>

            <div className="floating-chip chip-one">
              <span>✓</span>
              Extracted
            </div>

            <div className="floating-chip chip-two">
              <span>✦</span>
              Analyzing
            </div>
          </div>
        </div>
      </section>

      <section className="section-heading">
        <div>
          <h2>System overview</h2>
          <p>Everything is ready when you are.</p>
        </div>
      </section>

      <section className="health-grid">
        <HealthCard
          label="Backend"
          value={
            checking ? "Checking..." : backendConnected ? "Connected" : "Unavailable"
          }
          status={checking ? "checking" : backendConnected ? "connected" : "error"}
          error={!checking && healthError ? healthError : null}
        />

        <HealthCard
          label="Database"
          value={
            checking
              ? "Checking..."
              : databaseConnected
                ? "Connected"
                : "Unavailable"
          }
          status={
            checking ? "checking" : databaseConnected ? "connected" : "error"
          }
        />

        <HealthCard label="Workflow" value="Ready" status="connected" />
      </section>

      <section className="activity-section">
        <div className="section-heading">
          <div>
            <h2>Recent activity</h2>
            <p>Your latest document workflows.</p>
          </div>
        </div>

        {recentRuns.length === 0 && runsLoaded && (
          <div className="empty-activity">
            <div className="empty-icon">✦</div>

            <div>
              <h3>No recent activity</h3>
              <p>Upload your first document to start an analysis workflow.</p>
            </div>
          </div>
        )}

        {recentRuns.length > 0 && (
          <div className="run-list">
            {recentRuns.map((run) => (
              <button
                key={run.id}
                type="button"
                className="run-row"
                onClick={() => onOpenRun(run.id)}
              >
                <StatusDot status={run.status} />

                <span className="run-row-name">Run {run.id.slice(0, 8)}…</span>

                <span className="run-row-stage">{run.current_stage}</span>

                <span className="run-row-review">{run.review_status}</span>

                <span className="run-row-arrow">→</span>
              </button>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
