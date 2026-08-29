"use client";

import { useMemo, useState } from "react";

const BACKEND = "https://superdocs-backend-ihun.onrender.com";
const GITHUB_SRC =
  "https://github.com/Abhay-SKulkarni123/SuperDocs/tree/main/backend";

const OLD_SOP = `SOP-401: Cleaning Procedure
Revision 3

1. Purpose
This procedure defines the cleaning steps for production line A.

2. Scope
All operators on Line A.

3. Procedure
3.1 Wear PPE before entering the clean room.
3.2 Rinse all surfaces with water.
3.3 Apply cleaning agent and wait 5 minutes.
3.4 Rinse again and inspect.

4. Frequency
Daily after last shift.`;

const NEW_SOP = `SOP-401: Cleaning Procedure
Revision 4

1. Purpose
This procedure defines the cleaning steps for production line A.

2. Scope
All operators and supervisors on Line A.

3. Procedure
3.1 Wear PPE before entering the clean room.
3.2 Rinse all surfaces with water.
3.3 Apply cleaning agent and wait 10 minutes.
3.4 Rinse again and inspect.
3.5 Log the result in the cleaning tracker.

4. Frequency
Twice daily: after lunch and after last shift.`;

const SAMPLE_RESEARCH = `# Market Analysis: Q4 2026

## Summary
The enterprise document intelligence market is growing at 15% CAGR.
Key drivers include regulatory compliance and audit readiness.

## Key Findings
- Document review automation saves 60% of analyst time
- Regulatory compliance is the top buyer motivation
- Cloud-based solutions dominate new deployments
- AI-powered extraction reduces manual data entry by 80%

## Competitive Landscape
Major players include DocuSign, Ironclad, and emerging startups.
The market is fragmented with no single dominant platform.
Pricing ranges from $10/user/month to enterprise custom quotes.`;

interface TrainingPacket {
  role: string;
  revision_number: string;
  handout_content: string;
  quiz_questions: { question: string; answer: string; type: string }[];
  attestation_content: string;
}

interface TrainingResponse {
  delta_count: number;
  revision_number: string;
  packets: TrainingPacket[];
}

interface ReportResponse {
  title: string;
  summary: string;
  findings: string[];
  report: string;
  exported?: boolean;
}

async function postJson(url: string, body: unknown): Promise<unknown> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text.slice(0, 200)}`);
  }
  return res.json();
}

// ---------------------------------------------------------------------------
// Robust, safety-focused Markdown renderer (headings, bullets, bold, code).
// It never emits raw markdown syntax unless the user opens the raw view.
// ---------------------------------------------------------------------------

function renderInline(text: string): React.ReactNode[] {
  // Split on **bold** and `code` spans, decoding any escaped sequences.
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, i) => {
    if (/^\*\*[^*]+\*\*$/.test(part))
      return (
        <strong key={i} className="font-semibold text-ink">
          {part.slice(2, -2)}
        </strong>
      );
    if (/^`[^`]+`$/.test(part))
      return (
        <code
          key={i}
          className="rounded bg-surface px-1 py-0.5 font-mono text-[0.85em] text-accent"
        >
          {part.slice(1, -1)}
        </code>
      );
    return <span key={i}>{decodeEscapes(part)}</span>;
  });
}

function decodeEscapes(text: string): string {
  return text.replace(/\\n/g, " ").replace(/\\\*/g, "*").replace(/\\#/g, "#");
}

function Markdown({ text }: { text: string }) {
  const blocks = useMemo(() => text.split("\n"), [text]);
  return (
    <div className="space-y-1.5 text-sm leading-relaxed">
      {blocks.map((line, i) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={i} className="h-2" />;
        if (/^###\s+/.test(trimmed))
          return (
            <h4 key={i} className="pt-2 text-sm font-bold text-ink">
              {renderInline(trimmed.replace(/^###\s+/, ""))}
            </h4>
          );
        if (/^##\s+/.test(trimmed))
          return (
            <h3 key={i} className="pt-2 text-base font-bold text-ink">
              {renderInline(trimmed.replace(/^##\s+/, ""))}
            </h3>
          );
        if (/^#\s+/.test(trimmed))
          return (
            <h2
              key={i}
              className="pt-1 text-lg font-bold tracking-tight text-ink"
            >
              {renderInline(trimmed.replace(/^#\s+/, ""))}
            </h2>
          );
        if (/^\s*[-*]\s+/.test(trimmed))
          return (
            <div key={i} className="flex items-start gap-2">
              <span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
              <span className="text-muted">
                {renderInline(trimmed.replace(/^\s*[-*]\s+/, ""))}
              </span>
            </div>
          );
        if (/^\s*\d+\.\s+/.test(trimmed))
          return (
            <div key={i} className="flex items-start gap-2">
              <span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
              <span className="text-muted">
                {renderInline(trimmed.replace(/^\s*\d+\.\s+/, ""))}
              </span>
            </div>
          );
        return <p key={i} className="text-muted">{renderInline(trimmed)}</p>;
      })}
    </div>
  );
}

// ---------------------------------------------------------------------------

const cardCls =
  "rounded-xl border border-white/70 bg-white/70 p-6 shadow-[0_10px_30px_-18px_rgba(15,23,42,0.35)] backdrop-blur-sm";

const btnCls =
  "inline-flex items-center gap-2 rounded-lg bg-ink px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-ink/90 disabled:cursor-not-allowed disabled:opacity-50";

const btnGhostCls =
  "inline-flex items-center gap-2 rounded-lg border border-border bg-surface-soft px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:bg-surface";

type Loading = "training" | "report" | null;

function ChangeSummary({
  handout,
  deltaCount,
}: {
  handout: string;
  deltaCount: number;
}) {
  const counts = useMemo(() => {
    const added = handout.match(/(\d+)\s*new requirement\(s\) added/i);
    const removed = handout.match(/(\d+)\s*requirement\(s\) removed/i);
    const modified = handout.match(/(\d+)\s*requirement\(s\) modified/i);
    return {
      added: added ? parseInt(added[1], 10) : null,
      removed: removed ? parseInt(removed[1], 10) : null,
      modified: modified ? parseInt(modified[1], 10) : null,
    };
  }, [handout]);

  const chips: { label: string; value: number | null; color: string }[] = [
    { label: "Added", value: counts.added, color: "text-green-700" },
    { label: "Modified", value: counts.modified, color: "text-amber-700" },
    { label: "Removed", value: counts.removed, color: "text-red-700" },
  ];

  return (
    <div className={cardCls}>
      <div className="text-xs font-semibold uppercase tracking-wider text-subtle">
        Change summary
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        {chips.map((c) => (
          <span
            key={c.label}
            className="inline-flex items-baseline gap-1.5 rounded-lg border border-border bg-surface-soft px-3 py-1.5 text-sm"
          >
            <span className={`font-bold ${c.color}`}>
              {c.value === null ? "Total" : c.value}
            </span>
            <span className="text-muted">{c.label.toLowerCase()}</span>
          </span>
        ))}
        <span className="ml-auto text-xs text-subtle">
          {deltaCount} delta{deltaCount === 1 ? "" : "s"} total
        </span>
      </div>
    </div>
  );
}

export default function Task2Page() {
  const [oldSop, setOldSop] = useState(OLD_SOP);
  const [newSop, setNewSop] = useState(NEW_SOP);
  const [research, setResearch] = useState(SAMPLE_RESEARCH);

  const [training, setTraining] = useState<TrainingResponse | null>(null);
  const [report, setReport] = useState<ReportResponse | null>(null);

  const [loading, setLoading] = useState<Loading>(null);
  const [error, setError] = useState<{ message: string; detail?: string } | null>(
    null
  );
  const [showTech, setShowTech] = useState(false);
  const [showRawMarkdown, setShowRawMarkdown] = useState(false);
  const [copied, setCopied] = useState(false);

  async function runTraining() {
    setLoading("training");
    setError(null);
    setTraining(null);
    try {
      const data = (await postJson(`${BACKEND}/training-packet`, {
        old_sop_text: oldSop,
        new_sop_text: newSop,
      })) as TrainingResponse;
      setTraining(data);
    } catch (e) {
      setError(toUserError(e));
    } finally {
      setLoading(null);
    }
  }

  async function runReport() {
    setLoading("report");
    setError(null);
    setReport(null);
    setShowRawMarkdown(false);
    try {
      const data = (await postJson(`${BACKEND}/report`, {
        research_text: research,
      })) as ReportResponse;
      setReport(data);
    } catch (e) {
      setError(toUserError(e));
    } finally {
      setLoading(null);
    }
  }

  function toUserError(e: unknown): { message: string; detail?: string } {
    const err = e as Error;
    const detail = err.message;
    if (detail.startsWith("Failed to fetch")) {
      return {
        message: "Unable to reach the backend. Please try again.",
        detail,
      };
    }
    if (detail.startsWith("HTTP ")) {
      return {
        message: "The backend rejected the request. Please try again.",
        detail,
      };
    }
    return { message: "Something went wrong. Please try again.", detail };
  }

  async function copyMarkdown(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  }

  const roles = training ? training.packets.map((p) => p.role).join(", ") : "";

  return (
    <div className="min-h-full bg-background">
      <main className="mx-auto max-w-6xl px-6 py-12">
        {/* ===================== HEADER ===================== */}
        <div className="mb-4 text-xs font-semibold uppercase tracking-widest text-accent">
          Task 2 · Two Builds on SuperDocs · Live Demo
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">
          Task 2: Two independent engineering builds
        </h1>
        <p className="mt-4 max-w-3xl text-base leading-relaxed text-muted">
          Two focused implementations demonstrating deterministic document-diff
          processing and structured report generation. Each calls the real
          deployed backend — no external keys required.
        </p>

        {error && (
          <div className="mt-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            <p className="font-medium">{error.message}</p>
            {error.detail && (
              <>
                <button
                  onClick={() => setShowTech((s) => !s)}
                  className="mt-1 text-xs font-medium text-red-500 underline underline-offset-2"
                >
                  {showTech ? "Hide" : "Show"} technical details
                </button>
                {showTech && (
                  <pre className="mt-2 overflow-x-auto rounded-lg border border-red-100 bg-white/60 p-3 font-mono text-[11px] leading-relaxed text-red-700">
                    {error.detail}
                  </pre>
                )}
              </>
            )}
          </div>
        )}

        {/* ===================== BUILD 1 ===================== */}
        <section className="mt-10">
          <div className="rounded-t-2xl border border-white/70 bg-white/60 px-6 py-5 backdrop-blur-sm sm:flex sm:items-start sm:justify-between sm:gap-4">
            <div className="flex items-center gap-3">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-sm font-bold text-accent">
                1
              </span>
              <div>
                <div className="text-xs font-semibold uppercase tracking-widest text-accent">
                  Build 1
                </div>
                <h2 className="text-xl font-bold tracking-tight text-ink">
                  SOP Training Packet Generator
                </h2>
              </div>
            </div>
            <span className="mt-2 inline-flex items-center rounded-full border border-green-200 bg-green-50 px-3 py-1 text-[11px] font-medium text-green-700 sm:mt-0">
              ● deployed
            </span>
          </div>
          <div className="rounded-b-2xl border border-t-0 border-white/70 bg-white/70 px-6 pb-6 backdrop-blur-sm">
            <p className="mt-3 text-sm leading-relaxed text-subtle">
              What it demonstrates: SOP revision comparison, delta extraction,
              role-specific training material, quiz generation, and an
              attestation signed to the new revision.
            </p>

            <div className="mt-4 grid gap-4 lg:grid-cols-2">
              <div>
                <label className="text-xs font-semibold uppercase tracking-wider text-subtle">
                  Old SOP (superseded)
                </label>
                <textarea
                  value={oldSop}
                  onChange={(e) => setOldSop(e.target.value)}
                  rows={11}
                  className="mt-2 w-full resize-y rounded-lg border border-border bg-surface-soft p-3 font-mono text-xs leading-relaxed text-ink outline-none focus:border-accent"
                />
              </div>
              <div>
                <label className="text-xs font-semibold uppercase tracking-wider text-subtle">
                  New SOP (revision)
                </label>
                <textarea
                  value={newSop}
                  onChange={(e) => setNewSop(e.target.value)}
                  rows={11}
                  className="mt-2 w-full resize-y rounded-lg border border-border bg-surface-soft p-3 font-mono text-xs leading-relaxed text-ink outline-none focus:border-accent"
                />
              </div>
            </div>

            <div className="mt-4">
              <button onClick={runTraining} disabled={loading !== null} className={btnCls}>
                {loading === "training" ? (
                  <>
                    <Spinner /> Diffing…
                  </>
                ) : (
                  "Generate training packet"
                )}
              </button>
            </div>

            {training && (
              <div className="mt-6 space-y-4">
                <div className="flex flex-wrap items-center gap-3 text-sm">
                  <span className="text-xs font-semibold uppercase tracking-wider text-subtle">
                    Revision
                  </span>
                  <span className="rounded-full bg-accent-soft px-3 py-1 text-sm font-bold text-accent">
                    {training.revision_number}
                  </span>
                  <span className="text-xs font-semibold uppercase tracking-wider text-subtle">
                    Roles
                  </span>
                  <span className="text-sm text-muted">{roles}</span>
                </div>

                <ChangeSummary handout={training.packets[0].handout_content} deltaCount={training.delta_count} />

                <div className="grid gap-4 lg:grid-cols-2">
                  {training.packets.map((p: TrainingPacket) => (
                    <div key={p.role} className={cardCls}>
                      <div className="flex items-center justify-between">
                        <h3 className="text-sm font-bold capitalize text-ink">
                          {p.role} handout
                        </h3>
                        <span className="rounded-full border border-accent/20 bg-accent-soft px-2.5 py-0.5 text-[10px] font-medium text-accent">
                          Revision {p.revision_number}
                        </span>
                      </div>
                      <div className="mt-3 max-h-72 overflow-y-auto pr-1">
                        <Markdown text={p.handout_content} />
                      </div>

                      <div className="mt-4 border-t border-border pt-3">
                        <div className="text-xs font-semibold uppercase tracking-wider text-subtle">
                          Quiz
                        </div>
                        <ul className="mt-2 space-y-2 text-xs text-muted">
                          {p.quiz_questions.map(
                            (
                              q: TrainingPacket["quiz_questions"][number],
                              qi: number
                            ) => (
                              <li key={qi} className="leading-relaxed">
                                <span className="font-medium text-ink">Q{qi + 1}.</span>{" "}
                                {q.question}
                              </li>
                            )
                          )}
                        </ul>
                      </div>

                      <div className="mt-4 border-t border-border pt-3">
                        <div className="text-xs font-semibold uppercase tracking-wider text-subtle">
                          Attestation
                        </div>
                        <pre className="mt-2 whitespace-pre-wrap rounded-lg border border-dashed border-border bg-surface-soft p-3 font-mono text-[11px] leading-relaxed text-muted">
                          {p.attestation_content}
                        </pre>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>

        {/* ===================== BUILD 2 ===================== */}
        <section className="mt-14">
          <div className="rounded-t-2xl border border-white/70 bg-white/60 px-6 py-5 backdrop-blur-sm sm:flex sm:items-start sm:justify-between sm:gap-4">
            <div className="flex items-center gap-3">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-sm font-bold text-accent">
                2
              </span>
              <div>
                <div className="text-xs font-semibold uppercase tracking-widest text-accent">
                  Build 2
                </div>
                <h2 className="text-xl font-bold tracking-tight text-ink">
                  Report Writer MCP Skill
                </h2>
              </div>
            </div>
            <span className="mt-2 inline-flex items-center rounded-full border border-green-200 bg-green-50 px-3 py-1 text-[11px] font-medium text-green-700 sm:mt-0">
              ● deployed
            </span>
          </div>
          <div className="rounded-b-2xl border border-t-0 border-white/70 bg-white/70 px-6 pb-6 backdrop-blur-sm">
            <p className="mt-3 text-sm leading-relaxed text-subtle">
              What it demonstrates: messy research → structured report,
              MCP-compatible report-writing capability, a deterministic fallback
              when no external API key is available, and markdown-ready output.
            </p>

            <div className="mt-4">
              <label className="text-xs font-semibold uppercase tracking-wider text-subtle">
                Research output (from a conversation)
              </label>
              <textarea
                value={research}
                onChange={(e) => setResearch(e.target.value)}
                rows={10}
                className="mt-2 w-full resize-y rounded-lg border border-border bg-surface-soft p-3 font-mono text-xs leading-relaxed text-ink outline-none focus:border-accent"
              />
            </div>

            <div className="mt-4">
              <button onClick={runReport} disabled={loading !== null} className={btnCls}>
                {loading === "report" ? (
                  <>
                    <Spinner /> Structuring…
                  </>
                ) : (
                  "Write report"
                )}
              </button>
            </div>

            {report && (
              <div className="mt-6 space-y-4">
                <div className="grid gap-4 sm:grid-cols-3">
                  <div className={cardCls}>
                    <div className="text-xs font-semibold uppercase tracking-wider text-subtle">
                      Title
                    </div>
                    <div className="mt-1 text-sm font-semibold text-ink">
                      {report.title}
                    </div>
                  </div>
                  <div className={cardCls}>
                    <div className="text-xs font-semibold uppercase tracking-wider text-subtle">
                      Findings
                    </div>
                    <div className="mt-1 text-sm font-bold text-accent">
                      {report.findings.length}
                    </div>
                  </div>
                  <div className={cardCls}>
                    <div className="text-xs font-semibold uppercase tracking-wider text-subtle">
                      Export
                    </div>
                    <div className="mt-1 text-sm text-muted">
                      {report.exported
                        ? "Exported via SuperDocs"
                        : "Markdown ready"}
                    </div>
                  </div>
                </div>

                <div className={cardCls}>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="text-xs font-semibold uppercase tracking-wider text-subtle">
                      Generated report
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => copyMarkdown(report.report)}
                        className={btnGhostCls}
                      >
                        {copied ? "Copied ✓" : "Copy Markdown"}
                      </button>
                      <button
                        onClick={() => setShowRawMarkdown((s) => !s)}
                        className={btnGhostCls}
                      >
                        {showRawMarkdown ? "Hide Markdown" : "View Markdown"}
                      </button>
                    </div>
                  </div>

                  {showRawMarkdown ? (
                    <pre className="mt-3 max-h-96 overflow-x-auto rounded-lg border border-border bg-surface-soft p-4 font-mono text-xs leading-relaxed text-muted">
                      {report.report}
                    </pre>
                  ) : (
                    <div className="mt-3 max-h-[32rem] overflow-y-auto pr-1">
                      <Markdown text={report.report} />
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </section>

        {/* ===================== ENGINEERING DETAILS ===================== */}
        <section className="mt-12 rounded-2xl border border-white/70 bg-white/60 p-6 backdrop-blur-sm">
          <h2 className="text-sm font-bold uppercase tracking-widest text-ink">
            Engineering details
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-subtle">
            Both builds hit the live deployed backend. No external API keys are
            needed; each uses its deterministic path out of the box.
          </p>
          <div className="mt-4 grid gap-3 text-xs text-muted sm:grid-cols-3">
            <a
              href={GITHUB_SRC}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-lg border border-border bg-surface-soft p-3 transition-colors hover:bg-surface"
            >
              <div className="font-semibold text-ink">Backend</div>
              <div className="mt-0.5 break-all">{BACKEND}</div>
            </a>
            <div className="rounded-lg border border-border bg-surface-soft p-3">
              <div className="font-semibold text-ink">Build 1 · SOP packet</div>
              <div className="mt-0.5">
                <code>backend/app/api/training.py</code>
              </div>
            </div>
            <div className="rounded-lg border border-border bg-surface-soft p-3">
              <div className="font-semibold text-ink">Build 2 · Report Writer</div>
              <div className="mt-0.5">
                <code>backend/app/api/report.py</code>
              </div>
            </div>
          </div>
          <a
            href={GITHUB_SRC}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-accent hover:underline"
          >
            View source on GitHub →
          </a>
        </section>
      </main>
    </div>
  );
}

function Spinner() {
  return (
    <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/40 border-t-white" />
  );
}
