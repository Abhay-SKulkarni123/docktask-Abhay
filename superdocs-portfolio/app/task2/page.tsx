"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

const BACKEND = "https://superdocs-backend-ihun.onrender.com";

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
              {trimmed.replace(/^###\s+/, "")}
            </h4>
          );
        if (/^##\s+/.test(trimmed))
          return (
            <h3 key={i} className="pt-2 text-base font-bold text-ink">
              {trimmed.replace(/^##\s+/, "")}
            </h3>
          );
        if (/^#\s+/.test(trimmed))
          return (
            <h2 key={i} className="pt-1 text-lg font-bold tracking-tight text-ink">
              {trimmed.replace(/^#\s+/, "")}
            </h2>
          );
        if (/^\s*[-*]\s+/.test(trimmed))
          return (
            <div key={i} className="flex items-start gap-2">
              <span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
              <span className="text-muted">{trimmed.replace(/^\s*[-*]\s+/, "")}</span>
            </div>
          );
        return (
          <p key={i} className="text-muted">
            {trimmed.replace(/\*\*(.+?)\*\*/g, (_m: string, g: string) => `${g}`)}
          </p>
        );
      })}
    </div>
  );
}

const cardCls =
  "rounded-xl border border-white/70 bg-white/70 p-6 shadow-[0_10px_30px_-18px_rgba(15,23,42,0.35)] backdrop-blur-sm";

const btnCls =
  "inline-flex items-center gap-2 rounded-lg bg-ink px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-ink/90 disabled:cursor-not-allowed disabled:opacity-50";

export default function Task2Page() {
  const [oldSop, setOldSop] = useState(OLD_SOP);
  const [newSop, setNewSop] = useState(NEW_SOP);
  const [research, setResearch] = useState(SAMPLE_RESEARCH);

  const [training, setTraining] = useState<TrainingResponse | null>(null);
  const [report, setReport] = useState<ReportResponse | null>(null);

  const [loading, setLoading] = useState<"training" | "report" | null>(null);
  const [error, setError] = useState<string | null>(null);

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
      setError(`Training packet failed: ${(e as Error).message}`);
    } finally {
      setLoading(null);
    }
  }

  async function runReport() {
    setLoading("report");
    setError(null);
    setReport(null);
    try {
      const data = (await postJson(`${BACKEND}/report`, {
        research_text: research,
      })) as ReportResponse;
      setReport(data);
    } catch (e) {
      setError(`Report writer failed: ${(e as Error).message}`);
    } finally {
      setLoading(null);
    }
  }

  return (
    <div className="min-h-full bg-background">
      <header className="border-b border-border bg-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <Link href="/" className="flex items-center gap-2.5 text-ink">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent text-xs font-bold text-white">
              S
            </span>
            <span className="text-sm font-semibold tracking-tight">SuperDocs</span>
          </Link>
          <Link
            href="/"
            className="text-xs font-medium text-muted transition-colors hover:text-ink"
          >
            ← Back to portfolio
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-12">
        <div className="mb-4 text-xs font-semibold uppercase tracking-widest text-accent">
          Task 2 · Two Builds on SuperDocs · Live Demo
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">
          Run the builds
        </h1>
        <p className="mt-4 max-w-3xl text-base leading-relaxed text-muted">
          Both endpoints are live on{" "}
          <code className="rounded bg-surface px-1.5 py-0.5 text-xs text-accent">
            {BACKEND}
          </code>
          . Edit the inputs below (or use the preloaded fixtures) and call the
          real deployed API. The SOP packet runs the deterministic delta engine —
          no external keys required.
        </p>

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {error}
          </div>
        )}

        {/* ============ BUILD 1: SOP TRAINING PACKET ============ */}
        <section className="mt-10">
          <div className="flex items-center gap-2.5">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-xs font-bold text-accent">
              1
            </span>
            <h2 className="text-lg font-bold tracking-tight text-ink">
              SOP Training Packet Generator
            </h2>
          </div>
          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-subtle">
            Paste a superseded SOP and the new revision. The system diffs them
            line by line, extracts the deltas, and emits role-specific handouts
            (operator vs. supervisor), a quiz, and a read-and-understand
            attestation carrying the revision number.
          </p>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <div className={cardCls}>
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
            <div className={cardCls}>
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
              {loading === "training" ? "Diffing…" : "Generate training packet"}
            </button>
          </div>

          {training && (
            <div className="mt-6 space-y-4">
              <div className={cardCls}>
                <div className="flex flex-wrap items-center gap-3 text-sm">
                  <span className="text-xs font-semibold uppercase tracking-wider text-subtle">
                    Delta count
                  </span>
                  <span className="rounded-full bg-accent-soft px-3 py-1 text-sm font-bold text-accent">
                    {training.delta_count}
                  </span>
                  <span className="text-xs font-semibold uppercase tracking-wider text-subtle">
                    Revision
                  </span>
                  <span className="rounded-full bg-accent-soft px-3 py-1 text-sm font-bold text-accent">
                    {training.revision_number}
                  </span>
                  <span className="text-xs font-semibold uppercase tracking-wider text-subtle">
                    Roles
                  </span>
                  <span className="text-sm text-muted">
                    {training.packets.map((p: TrainingPacket) => p.role).join(", ")}
                  </span>
                </div>
              </div>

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
                        {p.quiz_questions.map((q: TrainingPacket["quiz_questions"][number], qi: number) => (
                          <li key={qi} className="leading-relaxed">
                            <span className="font-medium text-ink">Q{qi + 1}.</span>{" "}
                            {q.question}
                          </li>
                        ))}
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
        </section>

        {/* ============ BUILD 2: REPORT WRITER ============ */}
        <section className="mt-14 border-t border-border pt-10">
          <div className="flex items-center gap-2.5">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-xs font-bold text-accent">
              2
            </span>
            <h2 className="text-lg font-bold tracking-tight text-ink">
              Report Writer MCP Skill
            </h2>
          </div>
          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-subtle">
            Give it messy research straight from a conversation. The skill
            structures it into a headed report (title, executive summary, key
            findings) via deterministic heuristics when no API key is set —
            the same fallback the MCP <code className="text-accent">write_report</code> tool uses.
          </p>

          <div className="mt-4">
            <div className={cardCls}>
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
          </div>

          <div className="mt-4">
            <button onClick={runReport} disabled={loading !== null} className={btnCls}>
              {loading === "report" ? "Structuring…" : "Write report"}
            </button>
          </div>

          {report && (
            <div className="mt-6 space-y-4">
              <div className="grid gap-4 lg:grid-cols-3">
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
                    {report.exported ? "Exported via SuperDocs" : "Markdown ready"}
                  </div>
                </div>
              </div>

              <div className={cardCls}>
                <div className="text-xs font-semibold uppercase tracking-wider text-subtle">
                  Structured report
                </div>
                <div className="mt-3 max-h-96 overflow-y-auto pr-1">
                  <Markdown text={report.report} />
                </div>
              </div>
            </div>
          )}
        </section>

        <div className="mt-12 border-t border-border pt-6 text-xs text-subtle">
          Both calls hit the live deployed backend. Source:{" "}
          <a
            href="https://github.com/Abhay-SKulkarni123/SuperDocs/tree/main/backend"
            className="text-accent hover:underline"
            target="_blank"
            rel="noopener noreferrer"
          >
            backend/app/api/report.py &amp; training.py
          </a>
        </div>
      </main>
    </div>
  );
}
