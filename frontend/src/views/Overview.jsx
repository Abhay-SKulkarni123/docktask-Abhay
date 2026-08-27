import { useEffect, useState } from "react";
import { listRuns, checkHealth } from "../api.js";
import { filterSessionRuns } from "../session.js";

const WORKFLOW = [
  { num: "01", title: "Upload", text: "Add the documents you want to analyze — contracts, policies, SOPs." },
  { num: "02", title: "Analyze", text: "SuperDocs extracts content, evidence and structured information." },
  { num: "03", title: "Review", text: "Inspect evidence, conflicts and findings before accepting the result." },
  { num: "04", title: "Deliver", text: "Review the grounded report and approve the final output." },
];

const FEATURES = [
  {
    icon: "◈",
    title: "Grounded in evidence",
    text: "Every finding traces back to the exact source passage it came from.",
  },
  {
    icon: "⚡",
    title: "Conflicts surfaced",
    text: "Contradictory instructions across documents are flagged for review.",
  },
  {
    icon: "✓",
    title: "Human in the loop",
    text: "Nothing ships until you review the evidence and approve the deliverable.",
  },
];

export default function Overview({ onOpenRun, onStartAnalysis, onViewAll }) {
  const [runs, setRuns] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const [, setHealth] = useState("checking");

  useEffect(() => {
    let cancelled = false;

    (async () => {
      try {
        const data = await checkHealth();
        if (!cancelled) setHealth(data?.status === "ok" ? "connected" : "error");
      } catch {
        if (!cancelled) setHealth("error");
      }
    })();

    (async () => {
      try {
        const data = await listRuns();
        if (!cancelled) setRuns(filterSessionRuns(data));
      } catch {
        // no-op
      } finally {
        if (!cancelled) setLoaded(true);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  const latest = [...runs].reverse().slice(0, 5);

  return (
    <>
      <section className="hero">
        <div className="hero-eyebrow">Document intelligence</div>
        <h1>
          Turn complex documents into{" "}
          <span className="accent">review-ready intelligence</span>.
        </h1>
        <p className="lede">
          Upload your source documents. SuperDocs extracts information, connects
          findings back to evidence, identifies conflicts, and prepares a
          structured deliverable for human review.
        </p>
        <div className="hero-actions">
          <button className="btn btn-primary btn-lg" onClick={onStartAnalysis}>
            Start a new analysis
          </button>
          <span className="hero-note">
            Upload PDF, DOCX, TXT and more
          </span>
        </div>
      </section>

      <section className="workflow">
        <div className="section-label">How it works</div>
        <div className="workflow-grid">
          {WORKFLOW.map((step) => (
            <div className="workflow-step" key={step.num}>
              <div className="workflow-step-num">{step.num}</div>
              <h3>{step.title}</h3>
              <p>{step.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="features">
        <div className="section-label">Why SuperDocs</div>
        <div className="feature-grid">
          {FEATURES.map((f) => (
            <div className="feature" key={f.title}>
              <div className="feature-icon">{f.icon}</div>
              <h3>{f.title}</h3>
              <p>{f.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="latest">
        <div className="latest-head">
          <h2>Your analyses</h2>
          {latest.length > 0 && (
            <button className="btn btn-ghost" onClick={onViewAll}>
              View all →
            </button>
          )}
        </div>

        {loaded && latest.length === 0 && (
          <div className="empty">
            <div className="empty-icon">▤</div>
            <h3>No analyses yet</h3>
            <p>
              Upload your first documents to see how SuperDocs extracts,
              connects, and prepares them for review.
            </p>
            <button className="btn btn-primary" onClick={onStartAnalysis}>
              Start your first analysis
            </button>
          </div>
        )}

        {latest.length > 0 && (
          <div className="latest-list">
            {latest.map((run) => (
              <button
                key={run.id}
                className="run-card"
                onClick={() => onOpenRun(run.id)}
              >
                <div className="run-card-main">
                  <div className="run-card-title">
                    {labelRun(run)}
                  </div>
                  <div className="run-card-meta">
                    {run.created_at
                      ? new Date(run.created_at).toLocaleString()
                      : ""}{" "}
                    · {friendlyStage(run.current_stage)} · {friendlyReview(run.review_status)}
                  </div>
                </div>
                <div className="run-card-right">
                  <StatusBadge status={run.status} />
                  <span style={{ color: "var(--ink-4)" }}>→</span>
                </div>
              </button>
            ))}
          </div>
        )}

        <div className="system-strip">
          <span className={`status-dot ${""}`} />
          System ready — analyses run locally against your documents.
        </div>
      </section>
    </>
  );
}

function labelRun(run) {
  const n = String(run.id).split("-")[0];
  return `Analysis #${n}`;
}

function friendlyStage(stage) {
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

function friendlyReview(s) {
  if (!s || s === "pending") return "";
  const map = { approved: "Approved", rejected: "Rejected" };
  return map[s] || s;
}

function StatusBadge({ status }) {
  const map = {
    completed: ["badge-success", "Complete"],
    complete: ["badge-success", "Complete"],
    running: ["badge-active", "Processing"],
    pending: ["badge-active", "Queued"],
    failed: ["badge-danger", "Failed"],
    paused: ["badge-watch", "In review"],
  };
  const [cls, label] = map[status] || ["badge-neutral", status];
  return (
    <span className={`badge ${cls}`}>
      <span className="dot" />
      {label}
    </span>
  );
}
