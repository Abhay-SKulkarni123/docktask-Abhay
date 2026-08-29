import { useCallback, useEffect, useRef, useState } from "react";
import StageStepper from "../components/StageStepper.jsx";
import AskPanel from "../components/AskPanel.jsx";
import {
  approveRun,
  createRule,
  detectConflicts,
  evaluateRules,
  generateFindings,
  getRunDetail,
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
  translateNetworkError,
} from "../api.js";

const PRIMARY_TABS = [
  ["overview", "Overview"],
  ["evidence", "Evidence"],
  ["findings", "Findings"],
  ["deliverable", "Deliverable"],
];

const SECONDARY_TABS = [
  ["conflicts", "Conflicts"],
  ["rules", "Rules"],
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
  const [actionSuccess, setActionSuccess] = useState(null);
  const [busy, setBusy] = useState(false);
  const [finalizing, setFinalizing] = useState(false);

  const [activeTab, setActiveTab] = useState("overview");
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
  const refreshRef = useRef(null);
  const loadTabDataRef = useRef(null);

  const refresh = useCallback(async () => {
    try {
      const data = await getRunDetail(runId);
      setDetail(data);
      setLoadError(null);
      return data;
    } catch (err) {
      setLoadError(translateNetworkError(err));
      return null;
    }
  }, [runId]);

  useEffect(() => {
    refreshRef.current = refresh;
  });

  const loadTabData = useCallback(
    async (tab) => {
      try {
        if (tab === "evidence") setEvidence(await listEvidence(runId));
        if (tab === "conflicts") setConflicts(await listConflicts(runId));
        if (tab === "findings") setFindings(await listFindings(runId));
        if (tab === "rules") setRules(await listRules(runId));
      } catch {
        // Tab data errors surface as empty lists
      }
    },
    [runId],
  );

  useEffect(() => {
    loadTabDataRef.current = loadTabData;
  });

  useEffect(() => {
    refreshRef.current?.();
  }, [refresh]);

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  useEffect(() => {
    const status = detail?.run?.status;
    if (status === "pending" || status === "running") {
      if (!pollRef.current) {
        pollRef.current = setInterval(() => refreshRef.current?.(), 2500);
      }
    } else if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, [detail?.run?.status]);

  useEffect(() => {
    if (detail) loadTabDataRef.current?.(activeTab);
  }, [activeTab, detail]);

  const run = detail?.run;
  const isReviewGate =
    run?.status === "paused" && run?.current_stage === "review";
  const isRejected = run?.review_status === "rejected";
  // State machine (backend semantics):
  //   pending  -> created/uploaded, processing NOT started  -> "Ready to analyze"
  //   running  -> processing is actively running            -> "Analysis in progress"
  //   paused   -> (review gate) ready for review
  //   completed-> approved
  //   failed   -> processing failed
  const isReadyToAnalyze = run?.status === "pending";
  const isProcessing = run?.status === "running";
  // The backend runs processing synchronously, so the browser is waiting on
  // the POST while the run is being analyzed. "busy" (after Start analysis)
  // therefore maps to the in-progress state until the run lands on review.
  const showProcessingActive = isProcessing || busy;
  const canApproveReject = isReviewGate && !isRejected;

  async function runAction(fn) {
    setBusy(true);
    setActionError(null);
    setActionSuccess(null);
    try {
      await fn();
      await refresh();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleFinalize() {
    setFinalizing(true);
    setActionError(null);
    setActionSuccess(null);
    try {
      await approveRun(runId);
      await refresh();
      setActionSuccess("Deliverable approved and finalized — analysis marked complete.");
    } catch (err) {
      setActionError(err.message);
    } finally {
      setFinalizing(false);
    }
  }

  if (loadError && !detail) {
    return (
      <>
        <button className="btn btn-ghost" type="button" onClick={onBack}>
          ← Back to analyses
        </button>
        <div className="banner banner-danger" style={{ marginTop: 16 }}>
          <span className="banner-icon">!</span>
          <span>{loadError}</span>
        </div>
      </>
    );
  }

  if (!detail) {
    return (
      <div style={{ padding: "80px 0", textAlign: "center", color: "var(--ink-3)" }}>
        <div className="spinner" style={{ margin: "0 auto 16px" }} />
        Loading analysis…
      </div>
    );
  }

  const docs = detail.documents || [];
  const openFindings = findings.filter((f) => f.status === "open").length;

  const tabCounts = {};
  if (evidence.length > 0) tabCounts.evidence = evidence.length;
  if (openFindings > 0) tabCounts.findings = openFindings;
  if (detail.deliverable?.content) tabCounts.deliverable = 1;
  if (conflicts.length > 0) tabCounts.conflicts = conflicts.length;
  if (rules.length > 0) tabCounts.rules = rules.length;

  const activeIsPrimary = PRIMARY_TABS.some(([k]) => k === activeTab);

  return (
    <>
      <div className="review-header">
        <div className="review-title-row">
          <div className="review-title">
            <h1>
              {labelRun(detail.run)}
              <StatusBadge status={run.status} />
            </h1>
            <div className="review-subtitle">
              {reviewLabel(run.review_status)} · created{" "}
              {formatDate(run.created_at)}
              {timingsLabel(run)}
            </div>
          </div>
          <div className="topbar-actions">
            <button className="btn btn-secondary" type="button" onClick={onBack}>
              ← Back
            </button>
            {(run.status === "pending" || run.status === "failed") && (
              <button
                className="btn btn-primary"
                type="button"
                disabled={busy}
                onClick={() => runAction(() => processRun(runId))}
              >
                {busy
                  ? "Starting…"
                  : run.status === "failed"
                    ? "Retry analysis"
                    : "Start analysis"}
              </button>
            )}
          </div>
        </div>

        <StageStepper currentStage={run.current_stage} runStatus={run.status} />
      </div>

      {run.ai_degraded && (
        <div className="banner banner-warning">
          <span className="banner-icon">⚠</span>
          <span>
            <strong>AI unavailable — deterministic analysis used.</strong>{" "}
            The analysis completed using rule-based methods, so the evidence,
            findings, and report are deterministic rather than LLM-generated.
          </span>
        </div>
      )}

      {isReadyToAnalyze && (
        <div className="state-card state-ready">
          <div className="state-icon">▶</div>
          <div className="state-copy">
            <h3>Ready to analyze</h3>
            <p>
              Your documents are ready. Start analysis to extract evidence,
              identify findings, and generate the deliverable.
            </p>
          </div>
          <button
            className="btn btn-primary"
            type="button"
            disabled={busy}
            onClick={() => runAction(() => processRun(runId))}
          >
            {busy ? "Starting…" : "Start analysis"}
          </button>
        </div>
      )}

      {showProcessingActive && (
        <div className="state-card state-progress">
          <div className="state-icon">
            <div className="spinner" />
          </div>
          <div className="state-copy">
            <h3>Analysis in progress</h3>
            <p>
              SuperDocs is extracting evidence, checking findings against your
              documents, and generating the deliverable. This may take a
              moment.
            </p>
          </div>
        </div>
      )}

      {canApproveReject && (
        <div className="state-card state-review">
          <div className="state-icon">✓</div>
          <div className="state-copy">
            <h3>Analysis ready for review</h3>
            <p>
              {docs.length} document{docs.length !== 1 ? "s" : ""} analyzed ·{" "}
              {openFindings} open finding{openFindings !== 1 ? "s" : ""} ·{" "}
              {(conflicts.length || detail.conflicts_count || 0)} conflict
              {(conflicts.length || detail.conflicts_count || 0) !== 1 ? "s" : ""}.
              Review the evidence and findings below, then approve the
              deliverable.
            </p>
          </div>
          <button
            className="btn btn-primary"
            type="button"
            onClick={() => setActiveTab("deliverable")}
          >
            Read deliverable
          </button>
        </div>
      )}

      {run?.status === "completed" && (
        <div className="state-card state-complete">
          <div className="state-icon">✓</div>
          <div className="state-copy">
            <h3>Analysis complete</h3>
            <p>
              This deliverable was approved and finalized
              {run.review_status === "approved" ? " (Approved)" : ""}.
              {run.completed_at ? ` Completed ${formatDate(run.completed_at)}.` : ""}
            </p>
          </div>
        </div>
      )}
      {finalizing && (
        <div className="banner banner-success">
          <span className="banner-icon">
            <span className="spinner" />
          </span>
          <span>
            <strong>Finalizing deliverable…</strong> Approving and marking this
            analysis as complete.
          </span>
        </div>
      )}

      {run?.status === "failed" && (
        <div className="state-card state-failed">
          <div className="state-icon">!</div>
          <div className="state-copy">
            <h3>Analysis failed</h3>
            <p>
              {run?.error_message ||
                "Something went wrong during analysis. You can retry."}
            </p>
          </div>
          {!isRejected && (
            <button
              className="btn btn-primary"
              type="button"
              disabled={busy}
              onClick={() => runAction(() => processRun(runId))}
            >
              {busy ? "Starting…" : "Retry analysis"}
            </button>
          )}
        </div>
      )}

      {canApproveReject && (
        <div className="review-actions">
          <div className="review-actions-copy">
            <strong>Approve to finalize &amp; complete</strong>
            <span>
              Review the evidence and findings, then approve to finalize the
              deliverable and mark this analysis complete.
            </span>
          </div>
          <div className="review-actions-buttons">
            <button
              className="btn btn-success"
              type="button"
              disabled={busy}
              onClick={handleFinalize}
            >
              {finalizing ? "Finalizing…" : "✓ Approve"}
            </button>
            <button
              className="btn btn-danger"
              type="button"
              disabled={busy}
              onClick={() =>
                runAction(async () => {
                  await rejectRun(runId);
                  setActionSuccess("Run rejected — this cannot be undone.");
                })
              }
            >
              ✕ Reject
            </button>
            <button
              className="btn btn-secondary"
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
          </div>
        </div>
      )}

      {isRejected && (
        <div className="banner banner-danger">
          <span className="banner-icon">!</span>
          <span>This run was rejected and cannot be reprocessed.</span>
        </div>
      )}

      {actionError && (
        <div className="banner banner-danger">
          <span className="banner-icon">!</span>
          <span>{actionError}</span>
        </div>
      )}
      {actionSuccess && (
        <div className="banner banner-success">
          <span className="banner-icon">✓</span>
          <span>{actionSuccess}</span>
        </div>
      )}

      {activeTab === "overview" && (
        <div className="overview-grid">
          <div className="overview-tile">
            <div className="tile-label">Documents</div>
            <div className="tile-value">{docs.length}</div>
            <div className="tile-hint">
              {docs.reduce((s, d) => s + (d.word_count || 0), 0).toLocaleString()}{" "}
              words total
            </div>
          </div>
          <div className="overview-tile clickable" onClick={() => setActiveTab("findings")}>
            <div className="tile-label">Open findings</div>
            <div className="tile-value">{openFindings}</div>
            <div className="tile-hint">{findings.length} total</div>
          </div>
          <div className="overview-tile clickable" onClick={() => setActiveTab("conflicts")}>
            <div className="tile-label">Conflicts</div>
            <div className="tile-value">{conflicts.length || detail.conflicts_count || 0}</div>
            <div className="tile-hint">between instructions</div>
          </div>
          <div className="overview-tile clickable" onClick={() => setActiveTab("deliverable")}>
            <div className="tile-label">Deliverable</div>
            <div className="tile-value" style={{ fontSize: 15, paddingTop: 7 }}>
              {detail.deliverable?.content ? "Ready" : "Not generated"}
            </div>
            <div className="tile-hint">
              {detail.conflicts_count || 0} conflicts · {openFindings} open findings
            </div>
          </div>
        </div>
      )}

      {activeIsPrimary ? (
        <div className="tab-bar" role="tablist" aria-label="Primary sections">
          {PRIMARY_TABS.map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={activeTab === key}
              className={`tab ${activeTab === key ? "active" : ""}`}
              onClick={() => setActiveTab(key)}
            >
              {label}
              {tabCounts[key] != null && (
                <span className="count">{tabCounts[key]}</span>
              )}
            </button>
          ))}
        </div>
      ) : (
        <div className="tab-bar" role="tablist" aria-label="Secondary sections">
          {SECONDARY_TABS.map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={activeTab === key}
              className={`tab ${activeTab === key ? "active" : ""}`}
              onClick={() => setActiveTab(key)}
            >
              {label}
              {tabCounts[key] != null && (
                <span className="count">{tabCounts[key]}</span>
              )}
            </button>
          ))}
        </div>
      )}

      {activeTab === "overview" && (
        <OverviewTab run={run} docs={docs} onSelectTab={setActiveTab} />
      )}

      {activeTab === "evidence" && (
        <EvidenceTab items={evidence} />
      )}

      {activeTab === "findings" && (
        <FindingsTab
          items={findings}
          busy={busy}
          onResolve={(id) =>
            runAction(async () => {
              await resolveFinding(runId, id);
              setFindings(await listFindings(runId));
            })
          }
        />
      )}

      {activeTab === "deliverable" && (
        <DeliverableTab
          deliverable={detail.deliverable}
          aiDegraded={run?.ai_degraded}
          status={run?.status}
          evidence={evidence}
          documents={docs}
          onReview={() => setActiveTab("evidence")}
          onFindings={() => setActiveTab("findings")}
          onBackOverview={() => setActiveTab("overview")}
        />
      )}

      {activeTab === "conflicts" && (
        <ConflictsTab
          items={conflicts}
          busy={busy}
          onDetect={() =>
            runAction(async () => {
              await detectConflicts(runId);
              setConflicts(await listConflicts(runId));
            })
          }
        />
      )}

      {activeTab === "rules" && (
        <RulesTab
          items={rules}
          busy={busy}
          name={ruleName}
          requirement={ruleRequirement}
          severity={ruleSeverity}
          onName={setRuleName}
          onRequirement={setRuleRequirement}
          onSeverity={setRuleSeverity}
          onAdd={() =>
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
          onEvaluate={() =>
            runAction(async () => {
              await evaluateRules(runId);
              setFindings(await listFindings(runId));
            })
          }
        />
      )}

      {activeTab === "search" && (
        <SearchTab
          query={searchQuery}
          onQuery={setSearchQuery}
          results={searchResults}
          onSearch={() =>
            searchDocuments(runId, searchQuery.trim())
              .then(setSearchResults)
              .catch(() => setSearchResults([]))
          }
        />
      )}

      {activeTab === "watcher" && (
        <WatcherTab
          watchDir={watchDir}
          onWatchDir={setWatchDir}
          watcher={watcher}
          busy={busy}
          onStart={() =>
            runAction(async () => {
              setWatcher(await startWatcher(runId, watchDir.trim()));
            })
          }
          onStop={() =>
            runAction(async () => {
              await stopWatcher(runId);
              setWatcher({ active: false });
            })
          }
        />
      )}

      <AskPanel
        runId={runId}
        activeTab={activeTab}
        hasEvidence={evidence.length > 0}
        onNavigateToEvidence={() => setActiveTab("evidence")}
      />
    </>
  );
}

/* =====================================================================
   Tab panels
   ===================================================================== */

function OverviewTab({ run, docs, onSelectTab }) {
  const totalWords = docs.reduce((s, d) => s + (d.word_count || 0), 0);
  const mimes = docs.map((d) => d.mime_type || "file");
  const uniqueMimes = [...new Set(mimes)];

  return (
    <section className="panel">
      <div className="panel-title">Documents — {docs.length}</div>
      <div className="panel-desc">
        {totalWords.toLocaleString()} words · {uniqueMimes.join(", ")}
      </div>
      {docs.length === 0 ? (
        <div className="empty">
          <div className="empty-icon">▤</div>
          <h3>No documents uploaded</h3>
          <p>Upload documents on the New analysis page, then process this run.</p>
        </div>
      ) : (
        <div className="doc-grid">
          {docs.map((doc) => (
            <div key={doc.id} className="doc-card">
              <div className="doc-card-mime">{doc.mime_type || "file"}</div>
              <div className="doc-card-name">{doc.filename}</div>
              <div className="doc-card-stats">
                {doc.word_count ?? "—"} words · {doc.sentence_count ?? "—"} sentences
              </div>
              {Array.isArray(doc.key_entities) && doc.key_entities.length > 0 && (
                <div className="chip-row">
                  {doc.key_entities.slice(0, 5).map((entity, i) => (
                    <span key={i} className="chip">
                      {typeof entity === "string" ? entity : JSON.stringify(entity)}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <div style={{ display: "flex", gap: 10, marginTop: 24, flexWrap: "wrap" }}>
        <button className="btn btn-ghost" type="button" onClick={() => onSelectTab("evidence")}>
          Review evidence →
        </button>
        <button className="btn btn-ghost" type="button" onClick={() => onSelectTab("deliverable")}>
          Deliverable →
        </button>
      </div>
      {run && run.error_message && (
        <div className="banner banner-danger" style={{ marginTop: 20 }}>
          <span className="banner-icon">!</span>
          <span>{run.error_message}</span>
        </div>
      )}
    </section>
  );
}

function EvidenceTab({ items }) {
  return (
    <section className="panel">
      {items.length === 0 ? (
        <div className="empty">
          <div className="empty-icon">◇</div>
          <h3>No evidence yet</h3>
          <p>Evidence appears after the run is processed.</p>
        </div>
      ) : (
        <ul className="evidence-list">
          {items.map((item) => (
            <li key={item.id} className="evidence-item">
              <div className="evidence-claim">{item.claim}</div>
              <div className="evidence-source">
                <span className="dot-accent" />
                {item.document_id ? `Document ${String(item.document_id).split("-")[0]}` : "Source"}{" "}
                {item.start_offset != null
                  ? `· ${item.start_offset}–${item.end_offset}`
                  : ""}
              </div>
              <blockquote className="evidence-excerpt">{item.excerpt}</blockquote>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function FindingsTab({ items, busy, onResolve }) {
  return (
    <section className="panel">
      {items.length === 0 ? (
        <div className="empty">
          <div className="empty-icon">△</div>
          <h3>No findings yet</h3>
          <p>
            Generate findings at the review gate, or evaluate rules in the Rules
            tab.
          </p>
        </div>
      ) : (
        <ul className="finding-list">
          {items.map((finding) => (
            <li
              key={finding.id}
              className={`finding-item ${finding.status === "resolved" ? "resolved" : ""}`}
            >
              <div className="finding-head">
                <span className="finding-type">{finding.type}</span>
                <span className="finding-title">{finding.title}</span>
                {finding.severity && (
                  <span className={`severity ${String(finding.severity).toLowerCase()}`}>
                    {finding.severity}
                  </span>
                )}
                <span className="finding-ref">{finding.status}</span>
                {finding.status === "open" && (
                  <div className="finding-actions">
                    <button
                      className="btn btn-ghost"
                      type="button"
                      disabled={busy}
                      onClick={() => onResolve(finding.id)}
                    >
                      Resolve
                    </button>
                  </div>
                )}
              </div>
              <div className="finding-desc">{finding.description}</div>
              {Array.isArray(finding.evidence_json) && finding.evidence_json.length > 0 && (
                <div className="finding-refs">
                  {finding.evidence_json.map((ref, i) => (
                    <span key={i} className="finding-ref">
                      ↳ {String(ref.excerpt || ref.claim).slice(0, 60)}
                      {ref.start_offset != null
                        ? ` (${ref.start_offset}–${ref.end_offset})`
                        : ""}
                    </span>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function ConflictsTab({ items, busy, onDetect }) {
  return (
    <section className="panel">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 20 }}>
        <div className="panel-title" style={{ margin: 0 }}>
          {items.length} conflict{items.length !== 1 ? "s" : ""}
        </div>
        <button className="btn btn-secondary" type="button" disabled={busy} onClick={onDetect}>
          Detect conflicts
        </button>
      </div>
      {items.length === 0 ? (
        <div className="empty">
          <div className="empty-icon">⚡</div>
          <h3>No conflicts found</h3>
          <p>
            SuperDocs compares rules across documents. Conflicts appear if
            contradictory instructions are found.
          </p>
        </div>
      ) : (
        <ul className="conflict-list">
          {items.map((conflict) => (
            <li key={conflict.id} className="conflict-item">
              <div className="conflict-head">
                <span className={`severity ${String(conflict.severity).toLowerCase()}`}>
                  {conflict.severity}
                </span>
                <span className="conflict-title">{conflict.title}</span>
              </div>
              <div className="conflict-desc">{conflict.description}</div>
              {Array.isArray(conflict.evidence_json) && conflict.evidence_json.length > 0 && (
                <div className="conflict-sides">
                  {conflict.evidence_json.map((ref, i) => (
                    <div key={i} className="conflict-side">
                      <div className="side-label">
                        {ref.side === "left" ? "Source A" : "Source B"}
                      </div>
                      <div className="side-text">{ref.excerpt}</div>
                      <div className="side-source">
                        {ref.start_offset != null
                          ? `offset ${ref.start_offset}–${ref.end_offset}`
                          : "source"}
                      </div>
                    </div>
                  ))}
                  <div className="conflict-vs">vs</div>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function RulesTab({
  items,
  busy,
  name,
  requirement,
  severity,
  onName,
  onRequirement,
  onSeverity,
  onAdd,
  onEvaluate,
}) {
  return (
    <section className="panel">
      <div className="panel-title">Rules</div>
      <div className="panel-desc">
        Define compliance rules; SuperDocs checks them against document evidence.
      </div>
      <div className="rule-form">
        <div>
          <label className="field-label">Name</label>
          <input
            className="input"
            type="text"
            placeholder="Rule name"
            value={name}
            onChange={(e) => onName(e.target.value)}
          />
        </div>
        <div>
          <label className="field-label">Requirement</label>
          <input
            className="input"
            type="text"
            placeholder='e.g. "must contain a termination clause"'
            value={requirement}
            onChange={(e) => onRequirement(e.target.value)}
          />
        </div>
        <div>
          <label className="field-label">Severity</label>
          <select className="select" value={severity} onChange={(e) => onSeverity(e.target.value)}>
            <option value="low">low</option>
            <option value="medium">medium</option>
            <option value="high">high</option>
          </select>
        </div>
        <div style={{ alignSelf: "end" }}>
          <button
            className="btn btn-primary"
            type="button"
            disabled={busy || !name || !requirement}
            onClick={onAdd}
          >
            Add rule
          </button>
        </div>
      </div>
      <button
        className="btn btn-secondary"
        type="button"
        disabled={busy || items.length === 0}
        onClick={onEvaluate}
        style={{ marginBottom: 20 }}
      >
        Evaluate all rules
      </button>
      {items.length === 0 ? (
        <div className="empty">
          <div className="empty-icon">⬡</div>
          <h3>No rules yet</h3>
          <p>Rules are checked against document evidence to generate findings.</p>
        </div>
      ) : (
        <ul className="rule-list">
          {items.map((rule) => (
            <li key={rule.id} className="rule-item">
              <strong>{rule.name}</strong>
              <p>{rule.requirement}</p>
              <span className="finding-ref">{rule.severity}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function DeliverableTab({
  deliverable,
  aiDegraded,
  status,
  evidence = [],
  documents = [],
  onReview,
  onFindings,
  onBackOverview,
}) {
  const [copied, setCopied] = useState(false);

  if (!deliverable || !deliverable.content) {
    return (
      <section className="panel">
        <div className="empty">
          <div className="empty-icon">□</div>
          <h3>No deliverable yet</h3>
          <p>
            Run the analysis to generate a polished, grounded report from your
            documents.
          </p>
        </div>
      </section>
    );
  }

  // Build a lookup from evidence id -> evidence item so report claims can be
  // traced to the exact supporting excerpt and source document.
  const evidenceById = new Map(evidence.map((e) => [e.id, e]));
  const rawLinks = Array.isArray(deliverable.evidence_links)
    ? deliverable.evidence_links
    : [];
  // The backend may reference the same evidence from several report sections,
  // which makes the traceability list show the same source repeatedly. Dedupe
  // by evidence id (keeping the first claim that cites it).
  const evidenceLinks = [];
  const seenEvidence = new Set();
  for (const link of rawLinks) {
    const key = link?.evidence_id;
    if (!key || seenEvidence.has(key)) continue;
    seenEvidence.add(key);
    evidenceLinks.push(link);
  }
  // Only render links we can actually resolve to a loaded evidence item. This
  // prevents the section from showing raw/internal evidence UUIDs when the
  // corresponding record isn't present.
  const traceable = evidenceLinks.filter((link) => evidenceById.has(link.evidence_id));

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(
        `${deliverable.title || "Analysis report"}\n\n${stripReasoningBlock(deliverable.content)}`,
      );
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard unavailable; leave the Copy action silent.
    }
  };

  return (
    <section className="panel">
      <div className="deliverable-toolbar">
        <div className="deliverable-meta">
          <span className="mode-chip">
            <span className={`mode-dot ${aiDegraded ? "deterministic" : "ai"}`} />
            {aiDegraded ? "Deterministic analysis" : "AI-assisted analysis"}
          </span>
          <span className="deliverable-status">Status: {dlStatus(status, deliverable)}</span>
        </div>
        <div className="deliverable-actions">
          {onFindings && (
            <button className="btn btn-secondary btn-sm" type="button" onClick={onFindings}>
              Review findings
            </button>
          )}
          {onReview && (
            <button className="btn btn-secondary btn-sm" type="button" onClick={onReview}>
              View evidence
            </button>
          )}
          <button className="btn btn-secondary btn-sm" type="button" onClick={handleCopy}>
            {copied ? "Copied" : "Copy report"}
          </button>
        </div>
      </div>

      {aiDegraded && (
        <div className="banner banner-warning">
          <span className="banner-icon">⚠</span>
          <span>
            <strong>AI analysis was unavailable for part of this run.</strong>{" "}
            The results below were generated using deterministic, rule-based
            processing. They are complete and traceable to the source
            documents.
          </span>
        </div>
      )}

      <div className="document">
        <div className="document-body">
          <h1>{deliverable.title || "Analysis report"}</h1>
          <div className="document-meta">
            {documents.length > 0 && (
              <span>
                {documents.length} source document{documents.length !== 1 ? "s" : ""}
              </span>
            )}
            {typeof deliverable.updated_at === "string" && (
              <span>Updated {formatDate(deliverable.updated_at)}</span>
            )}
          </div>

          <MarkdownBlock text={stripReasoningBlock(deliverable.content)} />

          {documents.length > 0 && (
            <div className="report-sources">
              <div className="report-sec-title">Source documents</div>
              <div className="source-list">
                {documents.map((doc) => (
                  <div key={doc.id} className="source-card">
                    <div className="source-name">{doc.filename}</div>
                    {doc.summary && <div className="source-summary">{doc.summary}</div>}
                    <div className="source-stats">
                      {doc.word_count != null && `${doc.word_count} words`}
                      {doc.word_count != null && doc.sentence_count != null && " · "}
                      {doc.sentence_count != null && `${doc.sentence_count} sentences`}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {traceable.length > 0 && (
            <div className="report-evidence">
              <div className="report-sec-title">Traceability</div>
              <p className="report-sec-desc">
                How the claims in this report map to the evidence extracted from
                your documents.
              </p>
              <div className="trace-list">
                {traceable.map((link, i) => {
                  const item = evidenceById.get(link.evidence_id);
                  const sourceDoc = item
                    ? documents.find((d) => d.id === item.document_id)
                    : null;
                  return (
                    <div key={i} className="trace-item">
                      <div className="trace-claim">{link.claim}</div>
                      <button
                        className="trace-evidence"
                        type="button"
                        onClick={onReview}
                      >
                        <span className="trace-evidence-excerpt">{item.excerpt}</span>
                        <span className="trace-evidence-src">
                          {sourceDoc?.filename || `Document ${String(item.document_id).split("-")[0]}`}
                          {item.start_offset != null
                            ? ` · ${item.start_offset}–${item.end_offset}`
                            : ""}
                        </span>
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {onBackOverview && (
            <div className="report-footer-actions">
              <button className="btn btn-secondary" type="button" onClick={onBackOverview}>
                ← Back to overview
              </button>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Lightweight, dependency-free Markdown renderer.
// Renders the report content (deterministic or LLM-generated) as structured
// React elements — headings, paragraphs, lists, blockquotes, code, inline
// emphasis — instead of exposing raw markdown markers ( # , ** , - ) to the
// user. Content is trusted (produced by our own backend) and is rendered as
// text nodes, so no raw HTML is injected.
// ---------------------------------------------------------------------------
// Frontend safety net for report content. Strips model reasoning/drafting
// scaffolding that some providers leave in the deliverable, so the displayed
// and copied report is clean even if the backend has not yet regenerated the
// stored content:
//   - a leading " thinking ... response" reasoning block (everything before
//     the real report heading),
//   - stray reasoning-tag lines (lone " response", "<thinking>", etc.),
//   - trailing/embedded meta-process lines such as
//     "Final Output Generation: ...", "Final check", "Ready",
//     "Self-Correction", "Deconstruct Requirements".
// The actual report body is preserved verbatim.
// --- Reasoning / meta-commentary sanitizers ---------------------------------
// Defense-in-depth layered with the backend sanitizer so a disciplined model
// can NEVER leak drafting/reasoning into the displayed or copied report, even
// if the backend content still contains it.

// Exact self-review / self-audit headings a model sometimes APPENDS after the
// report (e.g. "Final Review:", "Output Review:", self/quality checklists).
// Anchored compound phrases so legitimate headings that merely CONTAIN
// "verification"/"review" (e.g. "Verification of Claims") are never removed.
const SELF_REVIEW_HEADING_RE = /^\s*(?:#{1,6}\s*)?(?:[*\-+>]\s*)?(?:final[\s-]*!?review|final\s+checks?|final\s+checklist|final\s+self[\s-]review|output[\s-]review|output\s+checks?|self[\s-]review|self[\s-]assessment|quality\s+(?:review|check|audit)|review\s+checklist|final\s+quality\s+check|final\s+verification\s+checklist|draft[\s-]checklist|output\s+verification|response\s+verification|verification\s+checklist)\s*:?\s*$/i;

// Self-audit Q&A checklist lines such as "Does it start with #? Yes.".
const CHKLIST_RE = /^\s*(?:[*\-+>]\s*|\d+[.)]\s*)?\*?\s*(?:does|is|are|was|were|did|has|have|can|should|will|would|must)\b.*\?\s*(?:yes|no|true|false|n\/?a)[.!]?\s*\*?\s*$/i;

// Exact meta-process headings/paragraphs (anchored so real content survives).
const META_PROCESS_RE = /^[#>*\s-]*(final\s+output\s+generation|output\s+generation|final\s+checks?|ready|self[\s-]correction(?:\s*\/\s*verification)?|verification\s+checklist|deconstruct\s+requirements|analyze\s+user\s+input|draft[\s-]?section|final\s+\[- ]?review)[\s:,.;-].*$/i;

// A reasoning wrapper tag exactly on its own line:  thinking,  response,
// <thinking>, </thinking>, [THINKING], [/REASONING], etc.
const REASONING_TAG_RE = /^\s*[<[/]*\s*(?:thinking|reasoning|scratchpad|chain\s*[- ]of[- ]thought|draft|response)\s*[>\]/]*\s*:?\s*$/i;

// A self-contained single-line reasoning wrapper, e.g. "thinking: ...  response".
const REASONING_INLINE_RE = /^\s*[<[/]*\s*(?:thinking|reasoning|scratchpad|chain\s*[- ]of[- ]thought)[\s:,.\->].*(?:<\/?|\[\/?)?\s*response\s*[>\]/]*\s*$/i;

// Introspective self-eval, e.g. "*Wait, let me check..." or "*Result looks solid.*".
const INTROSPECT_RE = /^\s*(?:\*\s*)?(?:(?:wait|ok|hmm|so|now)[,!.]?\s+let\s+me\s+(?:check|verify|re-?check|review|confirm)|(?:result|output|draft|draft\s+table|table)\s+looks?\s+(?:solid|good|correct|right|fine|clean)|this\s+(?:looks|seems|is|matches)\s+(?:solid|good|correct|right|fine|consistent|clean|on\s+track)|matches\s+all\s+constraints|final\s+output\s+generation|proceed\s+to\s+generate)/i;

// A fenced-code delimiter line (``` or ~~~, optionally with a language tag).
// LLM providers occasionally wrap the whole report in a code fence; the report
// is Markdown, not code, so these wrapper lines must be removed or the
// renderer shows the raw report (with `| ... |` pipes) instead of formatted
// content.
const FENCE_RE = /^\s*(?:```+|~~~+)\s*[a-zA-Z0-9_\-+#.]*\s*$/;

function headingLevel(line) {
  const m = /^(#{1,6})\s+/.exec(String(line || "").trim());
  return m ? m[1].length : null;
}

function titleNorm(line) {
  const lvl = headingLevel(line);
  if (lvl !== 1) return null;
  return String(line).replace(/^#{1,6}\s*/, "").trim().toLowerCase();
}

function stripReasoningBlock(text) {
  const lines = String(text || "")
    .split("\n")
    // Drop fenced-code wrapper lines (``` / ~~~) that some LLMs wrap the whole
    // report in, so the inner Markdown renders as a deliverable instead of raw
    // code (with `| ... |` pipes shown verbatim).
    .filter((l) => !FENCE_RE.test(l));

  // 0) Normalize any tab-separated (TSV) block into a pipe table FIRST so a
  //    legacy-registered Evidence Register with tabs renders as a real table
  //    instead of raw tab-delimited text.
  const tsvNormalized = [];
  for (let i = 0; i < lines.length; i += 1) {
    const ln = lines[i];
    const cells = ln.split("\t");
    if (cells.length >= 2 && cells.every((c) => c.trim() !== "")) {
      const block = [];
      let j = i;
      while (
        j < lines.length &&
        lines[j].trim() !== "" &&
        lines[j].split("\t").length >= 2 &&
        lines[j].split("\t").every((c) => c.trim() !== "")
      ) {
        block.push(lines[j]);
        j += 1;
      }
      if (block.length >= 2) {
        const hdr = block[0].split("\t").map((c) => c.trim());
        tsvNormalized.push(`| ${hdr.join(" | ")} |`);
        tsvNormalized.push(`| ${hdr.map(() => "---").join(" | ")} |`);
        for (let k = 1; k < block.length; k += 1) {
          tsvNormalized.push(`| ${block[k].split("\t").map((c) => c.trim()).join(" | ")} |`);
        }
        i = j - 1;
        continue;
      }
    }
    tsvNormalized.push(ln);
  }

  // 1) Drop any leading meta/reasoning preamble before the first real report
  //    title (`# ...`). The report IS the deliverable — keep from its title.
  let firstTitle = -1;
  for (let i = 0; i < tsvNormalized.length; i += 1) {
    if (titleNorm(tsvNormalized[i]) !== null) {
      firstTitle = i;
      break;
    }
  }
  const body = firstTitle > 0 ? tsvNormalized.slice(firstTitle) : tsvNormalized;

  // 2) Walk the body dropping reasoning wrapper blocks, stray reasoning-tag
  //    lines, meta-process lines, introspective lines, and (per paragraph)
  //    multi-sentence self-correction notes. Also cut a trailing self-review
  //    block once a real report title already appeared.
  const out = [];
  let sawTitle = false;
  for (let i = 0; i < body.length; i += 1) {
    const ln = body[i];
    const t = ln.trim();

    if (titleNorm(ln) !== null) {
      out.push(ln);
      sawTitle = true;
      continue;
    }
    if (!t) {
      out.push(ln);
      continue;
    }

    // Multi-line reasoning wrapper:  thinking ...  response / <thinking>...</thinking>.
    if (/^\s*[<[/]\s*(thinking|reasoning|scratchpad|chain\s*[- ]of[- ]thought|draft|response)/i.test(t)) {
      let depth = 1;
      i += 1;
      while (i < body.length && depth > 0) {
        const cl = body[i].trim();
        if (/^\s*[<[/]\s*(thinking|reasoning|scratchpad|chain\s*[- ]of[- ]thought|draft|response)/i.test(cl)) depth += 1;
        else if (REASONING_TAG_RE.test(cl)) depth -= 1;
        i += 1;
      }
      continue;
    }
    if (REASONING_INLINE_RE.test(t)) continue;

    // Stray reasoning-tag line.
    if (REASONING_TAG_RE.test(t)) continue;

    const isMetaStart =
      META_PROCESS_RE.test(ln) ||
      META_PROCESS_RE.test(t) ||
      INTROSPECT_RE.test(ln) ||
      INTROSPECT_RE.test(t);
    if (isMetaStart) {
      i += 1;
      while (i < body.length && body[i].trim()) i += 1;
      continue;
    }

    // Trailing self-review heading AFTER the report: cut it and everything
    // after (checklist + any duplicated report).
    if (sawTitle && SELF_REVIEW_HEADING_RE.test(t)) {
      // Drop this heading + all remaining lines.
      return out.join("\n").trim();
    }

    out.push(ln);
  }

  // 3) Trim a trailing run of bare checklist Q&A lines.
  let end = out.length;
  let removed = 0;
  while (end > 0) {
    let j = end;
    while (j > 0 && !out[j - 1].trim()) j -= 1;
    if (j === 0) break;
    if (CHKLIST_RE.test(out[j - 1])) {
      removed += 1;
      end = j - 1;
    } else break;
  }
  if (removed >= 1 && end <= out.length - 1) {
    out.splice(end, out.length - end);
  }

  // 4) Collapse a duplicated report (same "# title" re-appearing later).
  const finalOut = [];
  let title = null;
  for (let i = 0; i < out.length; i += 1) {
    const tn = titleNorm(out[i]);
    if (tn !== null) {
      if (title === tn) break; // repeat of the same title -> stop
      title = tn;
    } else if (title !== null && out[i].trim().toLowerCase() === title) {
      break; // repeated bare title line -> stop
    }
    finalOut.push(out[i]);
  }

  return finalOut.join("\n").trim();
}

export function MarkdownBlock({ text }) {
  const blocks = tokenizeMarkdown(String(text || ""));
  return (
    <div className="report">
      {blocks.map((b, i) => {
        switch (b.type) {
          case "h1":
          case "h2":
          case "h3":
          case "h4":
            return <div key={i} className={`report-h report-h-${b.level}`}>{renderInline(b.text)}</div>;
          case "hr":
            return <hr key={i} className="report-rule" />;
          case "ul":
            return (
              <ul key={i} className="report-list">
                {b.items.map((li, j) => (
                  <li key={j}>{renderInline(li)}</li>
                ))}
              </ul>
            );
          case "ol":
            return (
              <ol key={i} className="report-list report-ol">
                {b.items.map((li, j) => (
                  <li key={j}>{renderInline(li)}</li>
                ))}
              </ol>
            );
          case "blockquote":
            return (
              <blockquote key={i} className="report-quote">
                {renderInline(b.text)}
              </blockquote>
            );
          case "code":
            return (
              <pre key={i} className="report-pre">
                <code>{b.text}</code>
              </pre>
            );
          case "table":
            return (
              <div key={i} className="report-table-wrap">
                <table className="report-table">
                  {b.headers.length > 0 && (
                    <thead>
                      <tr>
                        {b.headers.map((h, hi) => (
                          <th key={hi}>{renderInline(h)}</th>
                        ))}
                      </tr>
                    </thead>
                  )}
                  <tbody>
                    {b.rows.map((row, ri) => (
                      <tr key={ri}>
                        {row.map((cell, ci) => (
                          <td key={ci}>{renderInline(cell)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          default:
            return (
              <p key={i} className="report-p">
                {renderInline(b.text)}
              </p>
            );
        }
      })}
    </div>
  );
}

function tokenizeMarkdown(text) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks = [];
  let i = 0;
  const inBlock = (type) => blocks.length && blocks[blocks.length - 1].type === type;

  const pushList = (item) => {
    const last = inBlock("ul") ? blocks[blocks.length - 1] : null;
    if (last) last.items.push(item);
    else blocks.push({ type: "ul", items: [item] });
  };
  const pushOrdered = (item) => {
    const last = inBlock("ol") ? blocks[blocks.length - 1] : null;
    if (last) last.items.push(item);
    else blocks.push({ type: "ol", items: [item] });
  };

  while (i < lines.length) {
    const raw = lines[i];
    const line = raw.trim();

    if (line === "") {
      i += 1;
      continue;
    }
    if (/^(```|~~~)/.test(line)) {
      const lang = line.replace(/^(```|~~~)\s*/, "");
      const buf = [];
      i += 1;
      while (i < lines.length && !/^(```|~~~)/.test(lines[i].trim())) {
        buf.push(lines[i]);
        i += 1;
      }
      i += 1;
      blocks.push({ type: "code", text: buf.join("\n"), lang });
      continue;
    }
    if (/^(#{1,6})\s/.test(line)) {
      const level = line.match(/^(#{1,6})/)[1].length;
      blocks.push({ type: "h" + level, level, text: line.replace(/^#{1,6}\s*/, "").trim() });
      i += 1;
      continue;
    }
    if (/^---+$/.test(line) || /^\*\*\*+$/.test(line)) {
      blocks.push({ type: "hr" });
      i += 1;
      continue;
    }
    if (/^>\s?/.test(line)) {
      const buf = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) {
        buf.push(lines[i].replace(/^>\s?/, ""));
        i += 1;
      }
      blocks.push({ type: "blockquote", text: buf.join(" ") });
      continue;
    }
    const ul = line.match(/^[-*]\s+(.*)/);
    if (ul) {
      pushList(ul[1]);
      i += 1;
      continue;
    }
    const ol = line.match(/^\d+[.)]\s+(.*)/);
    if (ol) {
      pushOrdered(ol[1]);
      i += 1;
      continue;
    }
    // GFM table: a header row followed by a |-| delimiter line, then body rows.
    if (
      line.includes("|") &&
      i + 1 < lines.length &&
      isTableDelimiter(lines[i + 1])
    ) {
      const headers = splitTableRow(line);
      const rows = [];
      i += 2;
      while (i < lines.length) {
        const rowLine = lines[i].trim();
        if (rowLine === "" || !rowLine.includes("|")) break;
        rows.push(splitTableRow(rowLine));
        i += 1;
      }
      blocks.push({ type: "table", headers, rows });
      continue;
    }
    blocks.push({ type: "p", text: line });
    i += 1;
  }

  return blocks;
}

// Split a GFM table row into cells, honoring escaped pipes (\|) and trimming.
function splitTableRow(raw) {
  let s = String(raw).trim();
  if (s.startsWith("|")) s = s.slice(1);
  if (s.endsWith("|") && !s.endsWith("\\|")) s = s.slice(0, -1);
  return s.split(/(?<!\\)\|/).map((cell) => cell.replace(/\\\|/g, "|").trim());
}

// A GFM delimiter row such as |---|---| or |:---:|:--:| (dashes + optional colons).
function isTableDelimiter(line) {
  const s = line.trim();
  if (!s.includes("|")) return false;
  const cells = splitTableRow(s);
  return cells.length > 0 && cells.every((c) => /^:?-{1,}:?$/.test(c));
}

// Convert inline markdown (**bold**, *italic*, `code`) into React elements.
function renderInline(text) {
  const parts = [];
  const regex = /(\*\*[^*]+\*\*)|(\*[^*]+\*)|(`[^`]+`)/g;
  let last = 0;
  let m;
  while ((m = regex.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index));
    if (m[1]) parts.push(<strong key={parts.length}>{m[1].slice(2, -2)}</strong>);
    else if (m[2]) parts.push(<em key={parts.length}>{m[2].slice(1, -1)}</em>);
    else if (m[3]) parts.push(<code key={parts.length}>{m[3].slice(1, -1)}</code>);
    last = regex.lastIndex;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

function dlStatus(status, deliverable) {
  if (status === "completed" || deliverable.status === "complete") return "Complete";
  if (deliverable.status) return deliverable.status;
  return "Draft";
}

function SearchTab({ query, onQuery, results, onSearch }) {
  return (
    <section className="panel">
      <div className="panel-title">Search</div>
      <div className="panel-desc">
        Search this run's documents semantically.
      </div>
      <div className="search-bar">
        <input
          className="input"
          type="text"
          placeholder="Search this run's documents…"
          value={query}
          onChange={(e) => onQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && query.trim()) onSearch();
          }}
        />
        <button className="btn btn-primary" type="button" disabled={!query.trim()} onClick={onSearch}>
          Search
        </button>
      </div>
      {Array.isArray(results) && results.length === 0 && (
        <div className="empty" style={{ padding: 32 }}>
          <div className="empty-icon">⌕</div>
          <h3>No results</h3>
          <p>No matching documents found.</p>
        </div>
      )}
      {Array.isArray(results) &&
        results.map((hit, i) => (
          <div key={hit.document_id ?? i} className="search-hit">
            <div className="search-hit-head">
              <span>{hit.filename || "Document"}</span>
              {hit.similarity != null && <span className="finding-ref">{hit.similarity}</span>}
            </div>
            <p>{hit.excerpt}</p>
          </div>
        ))}
    </section>
  );
}

function WatcherTab({ watchDir, onWatchDir, watcher, busy, onStart, onStop }) {
  return (
    <section className="panel">
      <div className="panel-title">Watcher</div>
      <div className="panel-desc">
        Watch a folder — new files that arrive are analyzed and the deliverable
        updates incrementally.
      </div>
      <div className="search-bar">
        <input
          className="input"
          type="text"
          placeholder="Absolute folder path to watch…"
          value={watchDir}
          onChange={(e) => onWatchDir(e.target.value)}
        />
        <button className="btn btn-primary" type="button" disabled={!watchDir.trim() || busy} onClick={onStart}>
          Start watching
        </button>
        <button className="btn btn-secondary" type="button" disabled={busy} onClick={onStop}>
          Stop
        </button>
      </div>
      {watcher && (
        <div className="system-strip" style={{ marginTop: 8 }}>
          <span className={`status-dot ${watcher.active ? "connected" : "error"}`} />
          {watcher.active ? "Watcher active" : "Watcher stopped"}
          {watcher.watch_dir && <span> · {watcher.watch_dir}</span>}
        </div>
      )}
    </section>
  );
}

/* =====================================================================
   Helpers
   ===================================================================== */

function labelRun(run) {
  return `Analysis #${String(run.id).split("-")[0]}`;
}

function reviewLabel(s) {
  const map = { pending: "Review pending", approved: "Approved", rejected: "Rejected" };
  return map[s] || "—";
}

function formatDate(d) {
  return d ? new Date(d).toLocaleString() : "—";
}

function timingsLabel(run) {
  if (run?.total_duration_ms == null) return "";
  return ` · ${formatMs(run.total_duration_ms)} total`;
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
