import { useCallback, useEffect, useRef, useState } from "react";
import StatusDot from "../components/StatusDot.jsx";
import StageStepper from "../components/StageStepper.jsx";
import {
  approveRun,
  createRule,
  detectConflicts,
  evaluateRules,
  generateFindings,
  getRunDetail,
  getWatcherStatus,
  listConflicts,
  listEvidence,
  listFindings,
  listRules,
  processRun,
  rejectRun,
  resolveFinding,
  searchDocuments,
  startWatcher,
  stopWatcher,
} from "../api.js";

const TABS = [
  ["documents", "Documents"],
  ["evidence", "Evidence"],
  ["conflicts", "Conflicts"],
  ["findings", "Findings"],
  ["rules", "Rules"],
  ["deliverable", "Deliverable"],
  ["search", "Search"],
  ["watcher", "Watcher"],
];

function formatMs(ms) {
  if (ms == null) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}

export default function RunDetail({ runId, onBack }) {
  const [detail, setDetail] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [busy, setBusy] = useState(false);

  const [activeTab, setActiveTab] = useState("documents");
  const [evidence, setEvidence] = useState([]);
  const [conflicts, setConflicts] = useState([]);
  const [findings, setFindings] = useState([]);
  const [rules, setRules] = useState([]);

  const [ruleName, setRuleName] = useState("");
  const [ruleRequirement, setRuleRequirement] = useState("");
  const [ruleSeverity, setRuleSeverity] = useState("medium");

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState(null);

  const [watchDir, setWatchDir] = useState("");
  const [watcher, setWatcher] = useState(null);

  const pollRef = useRef(null);

  const refresh = useCallback(async () => {
    try {
      const data = await getRunDetail(runId);
      setDetail(data);
      setLoadError(null);
      return data;
    } catch (err) {
      setLoadError(err.message);
      return null;
    }
  }, [runId]);

  useEffect(() => {
    refresh();

    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [refresh]);

  // Poll while the run is pending or running so stage changes appear live.
  useEffect(() => {
    const status = detail?.run?.status;

    if (status === "pending" || status === "running") {
      if (!pollRef.current) {
        pollRef.current = setInterval(refresh, 2500);
      }
    } else if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }

    return () => {};
  }, [detail?.run?.status, refresh]);

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  async function runAction(fn) {
    setBusy(true);
    setActionError(null);
    try {
      await fn();
      await refresh();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const loadTabData = useCallback(
    async (tab) => {
      try {
        if (tab === "evidence") setEvidence(await listEvidence(runId));
        if (tab === "conflicts") setConflicts(await listConflicts(runId));
        if (tab === "findings") setFindings(await listFindings(runId));
        if (tab === "rules") setRules(await listRules(runId));
      } catch {
        // Tab data errors surface as empty lists; primary errors are louder.
      }
    },
    [runId],
  );

  useEffect(() => {
    if (detail) loadTabData(activeTab);
  }, [activeTab, detail, loadTabData]);

  const run = detail?.run;
  const isReviewGate =
    run?.status === "paused" && run?.current_stage === "review";

  if (loadError && !detail) {
    return (
      <>
        <button className="text-button" type="button" onClick={onBack}>
          ← Back to runs
        </button>

        <div className="inline-error">{loadError}</div>
      </>
    );
  }

  if (!detail) {
    return (
      <div className="empty-activity">
        <div className="empty-icon">◷</div>
        <div>
          <h3>Loading run…</h3>
        </div>
      </div>
    );
  }

  const timings = run?.stage_timings || {};

  return (
    <>
      <button className="text-button" type="button" onClick={onBack}>
        ← Back to runs
      </button>

      <section className="panel run-header-panel">
        <div className="panel-header">
          <div>
            <span className="eyebrow">ANALYSIS RUN</span>

            <h2>
              Run {run.id.slice(0, 8)}…
              <StatusDot status={run.status} />
            </h2>
          </div>

          <div className="panel-actions">
            {(run.status === "pending" || run.status === "failed") && (
              <button
                className="primary-button"
                type="button"
                disabled={busy}
                onClick={() => runAction(() => processRun(runId))}
              >
                {busy ? "Processing…" : "Process run"}
              </button>
            )}

            {isReviewGate && (
              <>
                <button
                  className="primary-button"
                  type="button"
                  disabled={busy}
                  onClick={() => runAction(() => approveRun(runId))}
                >
                  Approve
                </button>

                <button
                  className="secondary-button"
                  type="button"
                  disabled={busy}
                  onClick={() => runAction(() => rejectRun(runId))}
                >
                  Reject
                </button>
              </>
            )}

            {isReviewGate && (
              <button
                className="secondary-button"
                type="button"
                disabled={busy}
                onClick={() =>
                  runAction(async () => {
                    await generateFindings(runId);
                    setFindings(await listFindings(runId));
                    setActiveTab("findings");
                  })
                }
              >
                Generate findings
              </button>
            )}
          </div>
        </div>

        <StageStepper currentStage={run.current_stage} runStatus={run.status} />

        <div className="run-meta-row">
          <span>Status: {run.status}</span>
          <span>Review: {run.review_status}</span>
          <span>Total time: {formatMs(run.total_duration_ms)}</span>
          {run.model_name && <span>Model: {run.model_name}</span>}
        </div>

        {Object.keys(timings).length > 0 && (
          <div className="cost-panel">
            <strong>Stage timings</strong>

            <div className="cost-bars">
              {Object.entries(timings).map(([stage, info]) => (
                <div key={stage} className="cost-bar-item">
                  <span>{stage}</span>
                  <div className="cost-bar-track">
                    <div
                      className="cost-bar-fill"
                      style={{
                        width: `${Math.min(
                          100,
                          ((info.duration_ms || 0) /
                            Math.max(
                              1,
                              ...Object.values(timings).map((t) => t.duration_ms || 0),
                            )) *
                            100,
                        )}%`,
                      }}
                    />
                  </div>
                  <em>{formatMs(info.duration_ms)}</em>
                </div>
              ))}
            </div>
          </div>
        )}

        {actionError && <div className="inline-error">{actionError}</div>}
      </section>

      <div className="tab-bar" role="tablist">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={activeTab === key}
            className={`tab-item ${activeTab === key ? "active" : ""}`}
            onClick={() => setActiveTab(key)}
          >
            {label}
          </button>
        ))}
      </div>

      {activeTab === "documents" && (
        <section className="panel">
          <div className="doc-grid">
            {detail.documents.map((doc) => (
              <div key={doc.id} className="health-card doc-card">
                <div className="health-card-top">
                  <span>{doc.mime_type}</span>
                </div>

                <strong>{doc.filename}</strong>

                {doc.summary && <p className="doc-summary">{doc.summary}</p>}

                <div className="doc-stats">
                  <span>{doc.word_count ?? "—"} words</span>
                  <span>{doc.sentence_count ?? "—"} sentences</span>
                </div>

                {Array.isArray(doc.key_entities) && doc.key_entities.length > 0 && (
                  <div className="chip-row">
                    {doc.key_entities.slice(0, 6).map((entity, i) => (
                      <span key={i} className="chip">
                        {typeof entity === "string" ? entity : JSON.stringify(entity)}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {activeTab === "evidence" && (
        <section className="panel">
          {evidence.length === 0 && (
            <p className="panel-empty">
              No evidence yet. Evidence appears after the run is processed.
            </p>
          )}

          <ul className="evidence-list">
            {evidence.map((item) => (
              <li key={item.id} className="evidence-card">
                <strong className="evidence-claim">{item.claim}</strong>

                <blockquote className="evidence-excerpt">{item.excerpt}</blockquote>

                <span className="evidence-location">
                  {item.start_offset != null
                    ? `offset ${item.start_offset}–${item.end_offset}`
                    : "location not resolved in source text"}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {activeTab === "conflicts" && (
        <section className="panel">
          <div className="panel-header">
            <h3>{conflicts.length} conflict(s)</h3>

            <button
              className="secondary-button"
              type="button"
              disabled={busy}
              onClick={() =>
                runAction(async () => {
                  await detectConflicts(runId);
                  setConflicts(await listConflicts(runId));
                })
              }
            >
              Detect conflicts
            </button>
          </div>

          {conflicts.length === 0 && (
            <p className="panel-empty">No conflicts detected between sources.</p>
          )}

          <ul className="conflict-list">
            {conflicts.map((conflict) => (
              <li key={conflict.id} className="conflict-card">
                <div className="conflict-title">
                  <StatusDot status="error" />
                  <strong>{conflict.title}</strong>
                  <span className="chip">{conflict.severity}</span>
                </div>

                <p>{conflict.description}</p>

                {Array.isArray(conflict.evidence_json) &&
                  conflict.evidence_json.length > 0 && (
                    <div className="conflict-sides">
                      {conflict.evidence_json.map((ref, i) => (
                        <div key={i} className={`conflict-side ${ref.side}`}>
                          <em>{ref.side === "left" ? "Source A" : "Source B"}</em>

                          <span>{ref.excerpt}</span>

                          <small>
                            {ref.start_offset != null
                              ? `offset ${ref.start_offset}–${ref.end_offset}`
                              : "offset not resolved"}
                          </small>
                        </div>
                      ))}
                    </div>
                  )}
              </li>
            ))}
          </ul>
        </section>
      )}

      {activeTab === "findings" && (
        <section className="panel">
          {findings.length === 0 && (
            <p className="panel-empty">
              No findings. Generate findings at the review gate, or evaluate
              rules in the Rules tab.
            </p>
          )}

          <ul className="finding-list">
            {findings.map((finding) => (
              <li key={finding.id} className={`finding-card ${finding.status}`}>
                <div className="finding-head">
                  <span className="chip">{finding.type}</span>

                  <strong>{finding.title}</strong>

                  <span className="chip">{finding.severity}</span>

                  <span className="chip status-chip">{finding.status}</span>

                  {finding.status === "open" && (
                    <button
                      className="text-button"
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        runAction(async () => {
                          await resolveFinding(runId, finding.id);
                          setFindings(await listFindings(runId));
                        })
                      }
                    >
                      Resolve
                    </button>
                  )}
                </div>

                <p>{finding.description}</p>

                {Array.isArray(finding.evidence_json) &&
                  finding.evidence_json.length > 0 && (
                    <div className="evidence-ref-row">
                      {finding.evidence_json.map((ref, i) => (
                        <span key={i} className="chip evidence-chip">
                          ↳ {String(ref.excerpt || ref.claim).slice(0, 60)}
                          {ref.start_offset != null
                            ? ` (offset ${ref.start_offset}–${ref.end_offset})`
                            : ""}
                        </span>
                      ))}
                    </div>
                  )}
              </li>
            ))}
          </ul>
        </section>
      )}

      {activeTab === "rules" && (
        <section className="panel">
          <div className="rule-form">
            <input
              type="text"
              placeholder="Rule name"
              value={ruleName}
              onChange={(e) => setRuleName(e.target.value)}
            />

            <input
              type="text"
              placeholder='Requirement — e.g. "must contain a termination clause"'
              value={ruleRequirement}
              onChange={(e) => setRuleRequirement(e.target.value)}
            />

            <select
              value={ruleSeverity}
              onChange={(e) => setRuleSeverity(e.target.value)}
            >
              <option value="low">low</option>
              <option value="medium">medium</option>
              <option value="high">high</option>
            </select>

            <div className="panel-actions">
              <button
                className="secondary-button"
                type="button"
                disabled={busy || !ruleName || !ruleRequirement}
                onClick={() =>
                  runAction(async () => {
                    await createRule(runId, {
                      name: ruleName,
                      requirement: ruleRequirement,
                      severity: ruleSeverity,
                    });
                    setRuleName("");
                    setRuleRequirement("");
                    setRules(await listRules(runId));
                  })
                }
              >
                Add rule
              </button>

              <button
                className="primary-button"
                type="button"
                disabled={busy || rules.length === 0}
                onClick={() =>
                  runAction(async () => {
                    await evaluateRules(runId);
                    setFindings(await listFindings(runId));
                  })
                }
              >
                Evaluate all rules
              </button>
            </div>
          </div>

          {rules.length === 0 ? (
            <p className="panel-empty">
              No rules yet. Rules are checked against document evidence.
            </p>
          ) : (
            <ul className="rule-list">
              {rules.map((rule) => (
                <li key={rule.id} className="rule-item">
                  <strong>{rule.name}</strong>

                  <p>{rule.requirement}</p>

                  <span className="chip">{rule.severity}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {activeTab === "deliverable" && (
        <section className="panel">
          {!detail.deliverable ? (
            <p className="panel-empty">
              The grounded deliverable appears here after processing. Every
              claim links back to source evidence.
            </p>
          ) : (
            <>
              <div className="panel-header">
                <h3>{detail.deliverable.title}</h3>

                <span className="chip">{detail.deliverable.status}</span>
              </div>

              <pre className="deliverable-content">
                {detail.deliverable.content}
              </pre>
            </>
          )}
        </section>
      )}

      {activeTab === "search" && (
        <section className="panel">
          <div className="search-row">
            <input
              type="text"
              placeholder="Search this run's documents semantically…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && searchQuery.trim()) {
                  searchDocuments(runId, searchQuery.trim())
                    .then(setSearchResults)
                    .catch(() => setSearchResults([]));
                }
              }}
            />

            <button
              className="primary-button"
              type="button"
              disabled={!searchQuery.trim()}
              onClick={() =>
                searchDocuments(runId, searchQuery.trim())
                  .then(setSearchResults)
                  .catch(() => setSearchResults([]))
              }
            >
              Search
            </button>
          </div>

          {Array.isArray(searchResults) && searchResults.length === 0 && (
            <p className="panel-empty">No matching documents.</p>
          )}

          {Array.isArray(searchResults) &&
            searchResults.map((hit) => (
              <div key={hit.document_id} className="health-card search-hit">
                <div className="health-card-top">
                  <span>{hit.filename}</span>
                  <span className="chip">{hit.similarity}</span>
                </div>

                <p className="doc-summary">{hit.excerpt}</p>
              </div>
            ))}
        </section>
      )}

      {activeTab === "watcher" && (
        <section className="panel">
          <p className="panel-empty">
            Watch a folder: new files arriving there are analyzed and the
            deliverable updates incrementally — untouched sections stay
            byte-identical.
          </p>

          <div className="search-row">
            <input
              type="text"
              placeholder="Absolute folder path to watch…"
              value={watchDir}
              onChange={(e) => setWatchDir(e.target.value)}
            />

            <button
              className="primary-button"
              type="button"
              disabled={!watchDir.trim() || busy}
              onClick={() =>
                runAction(async () => {
                  setWatcher(await startWatcher(runId, watchDir.trim()));
                })
              }
            >
              Start watching
            </button>

            <button
              className="secondary-button"
              type="button"
              disabled={busy}
              onClick={() =>
                runAction(async () => {
                  await stopWatcher(runId);
                  setWatcher({ active: false });
                })
              }
            >
              Stop
            </button>
          </div>

          {watcher && (
            <div className="run-meta-row">
              <span>
                Watcher:{" "}
                <StatusDot status={watcher.active ? "connected" : "error"} />
                {watcher.active ? " active" : " stopped"}
              </span>

              {watcher.watch_dir && <span>Folder: {watcher.watch_dir}</span>}
            </div>
          )}
        </section>
      )}
    </>
  );
}
