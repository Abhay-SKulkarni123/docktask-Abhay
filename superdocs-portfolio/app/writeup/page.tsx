const PROBLEM = [
  "Organizations run on piles of documents that describe the same reality and never quite agree. Vendor contracts have amendments that supersede pricing. Loan files have KYC forms that contradict sanction letters. Clinical protocols drift from site-level approvals. The pile never stops growing, and the disagreements are where the risk lives.",
  "I built a system that finds those disagreements, surfaces them as conflicts, and never silently resolves them. When new documents arrive it produces focused updates, not full re-runs, and can prove that untouched sections stayed exactly as they were.",
];

const TASK1 = [
  {
    h: "The Agentic System",
    body: [
      "Built with Python/FastAPI on the backend, PostgreSQL with pgvector for retrieval, React for the review interface, and an MCP server exposing the full flow to any compatible client.",
      "The pipeline moves through six visible stages (INGEST → EXTRACT → ANALYZE → REVIEW → COMMIT → COMPLETE) with per-document checkpoints. Kill the process mid-run and resume picks up at the next unprocessed document. No finished work is lost.",
      "Evidence extraction produces character offsets into source text. When an excerpt cannot be located, offsets are stored as NULL rather than fabricated, because a wrong offset is worse than an admitted gap.",
      "Rule evaluation checks documents against user-defined compliance rules and produces findings, each linked to evidence. A human resolves findings item by item; rejecting one does not discard the rest.",
      "The file watcher (watchdog with polling fallback) detects new arrivals, processes them through extraction and analysis, runs conflict detection against existing documents, and regenerates the deliverable incrementally. Checksum deduplication prevents double-processing.",
      "The MCP server exposes 14 tools including create_run, upload_document, process_run, approve_run, reject_run, list_findings, resolve_finding, generate_deliverable, and evaluate_rules. The entire flow, including the human gate, is drivable by a program.",
    ],
  },
];

const TASK2 = [
  {
    h: "SOP Training Packet",
    body: [
      "Diffs controlled SOP revisions line by line, extracts what actually changed, and generates role-specific delta-only handouts. An operator handout and a supervisor handout differ in content, not just the title.",
      "Each pack includes a quiz, a read-and-understand attestation form with the revision number in the header, and references to relevant procedure diagrams. Exports as PDF per role through the SuperDocs API.",
    ],
  },
  {
    h: "Report Writer MCP Skill",
    body: [
      "An agent skill packaged to the Agent Skills spec. Takes any agent's research output from a conversation and structures it into a headed, exportable report using deterministic heuristics or LLM-backed structuring when available.",
      "Topic-agnostic: it supplies the report-writing behavior, not any one industry's template. Exposes both MCP tools and REST endpoints.",
    ],
  },
];

const TASK3 = [
  "Ten real-world use cases with named buyers across procurement (Siemens, TCS, Flipkart), clinical trials (IQVIA, Parexel), banking (HDFC Bank, Bajaj Finserv), insurance (ICICI Lombard, Allianz), RFP compliance (Accenture Federal, L&T), pharma manufacturing (Sun Pharma, Dr. Reddy's, Biocon), policy management, M&A due diligence, regulatory compliance, and analyst research.",
  "Each is grounded in the actual system capabilities: eight map to the Task 1 pipeline, two map directly to the Task 2 builds. No one was contacted (market thinking, not outreach).",
];

const DECISIONS = [
  {
    title: "Deterministic fallback over mock",
    body: "Every LLM-backed component degrades to a real heuristic implementation when no API key is set. The system works on a fresh clone with zero cost, and the full suite passes with OPENAI_API_KEY=\"\".",
  },
  {
    title: "NULL offsets over fabricated ones",
    body: "When an excerpt cannot be located in source text, the system stores NULL rather than guessing. A fabricated offset is a worse failure than an admitted gap.",
  },
  {
    title: "Atomic claim over application locks",
    body: "Concurrent runs are isolated at the database level via atomic UPDATE ... WHERE status IN (PENDING, FAILED). No application-level locks. Two runs at the same time stay two runs.",
  },
  {
    title: "Checkpoint per document, not per run",
    body: "Each document is checkpointed after extraction and after analysis. Kill mid-run and resume skips completed documents. The incremental update test proves untouched sections stay byte-identical.",
  },
];

const ARCHITECTURE = {
  lead: "FastAPI core, PostgreSQL + pgvector retrieval, React review UI, and an MCP server exposing the full flow, with a deterministic fallback that works with zero keys.",
  layers: [
    {
      h: "Clients",
      items: [
        { name: "React Review UI", note: "8 tabs · stage stepper" },
        { name: "MCP Client", note: "Claude Code · Cursor (stdio)" },
        { name: "REST / OpenAPI", note: "25 routes" },
      ],
    },
    {
      h: "API & Orchestration",
      items: [
        { name: "FastAPI Application", note: "CORS · health · logging" },
        { name: "Run Orchestrator", note: "atomic claim · stage progression" },
      ],
    },
    {
      h: "Services",
      items: [
        { name: "LLM Service", note: "OpenAI + deterministic fallback" },
        { name: "Vector Store", note: "pgvector + keyword scoring" },
        { name: "Evaluation", note: "rules → findings" },
        { name: "MCP Server", note: "14 tools · stdio" },
      ],
    },
    {
      h: "Cross-cutting",
      items: [
        { name: "Per-document checkpoints", note: "resume after kill" },
        { name: "File Watcher", note: "watchdog + polling fallback" },
        { name: "Evidence tracing", note: "offsets → findings → deliverable" },
        { name: "Cost & timing", note: "recorded per stage" },
      ],
    },
    {
      h: "Data",
      items: [
        { name: "PostgreSQL 16", note: "7 models · Alembic migrations" },
        { name: "pgvector", note: "semantic search extension" },
        { name: "Local Filesystem", note: "uploads / directory" },
      ],
    },
  ],
  guarantees: [
    { title: "Concurrency", desc: "Atomic claim pattern: UPDATE with WHERE clause on status. Exactly one concurrent process wins. Tested with ThreadPoolExecutor." },
    { title: "Resume", desc: "Per-document checkpoints. Documents already extracted/analyzed are skipped on restart. No finished work is lost." },
    { title: "Error isolation", desc: "Failed runs don't corrupt other runs. Each run is an independent, guarded state machine." },
    { title: "Prompt injection", desc: "Documents treated as data, not commands. A dedicated regression test proves this." },
  ],
};

const VERIFICATION = [
  "The full suite (155 tests and now the expanded frontend/chat coverage) passes without live API keys. Coverage includes kill-and-resume, concurrent runs, prompt injection, byte-proof incremental updates, no-findings clean corpus, evidence offset accuracy, MCP dispatch, LLM fallback, and both Task 2 builds. A live E2E smoke test passed over HTTP.",
];

const LIMITATIONS = [
  "SuperDocs public API endpoints are inferred from the task document, not verified with a live key. The export path in both Task 2 builds is wired but unverified against the live service (assumption A3).",
  "Conflict detection uses value-equality heuristics rather than LLM-assisted reasoning. It catches factual contradictions but not semantic disagreements stated in different words.",
  "Stage timings are always recorded. Token counts and estimated cost exist on the data model but are not populated by the orchestrator.",
  "The file watcher registry is in-memory. Active watchers do not survive a server restart; checksum deduplication prevents double-processing on re-start.",
];

function H2({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="mt-10 text-lg font-bold tracking-tight text-ink">
      {children}
    </h2>
  );
}

export default function WriteupPage() {
  return (
    <div className="min-h-full bg-background">
      {/* Document */}
      <main className="mx-auto max-w-3xl px-6 py-12 sm:py-16">
        <div className="mb-4 text-xs font-semibold uppercase tracking-widest text-accent">
          One-Page Write-up · Task 4
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">
          What I Built
        </h1>
        <p className="mt-4 text-base leading-relaxed text-muted">
          An agentic document intelligence system that owns a pile of related
          documents end to end: it ingests them, extracts facts with
          character-level evidence tracing, evaluates them against
          user-defined rules, and produces grounded deliverables where every
          claim links to its source. A human gates every commit. A machine can
          drive the whole flow over MCP.
        </p>

        <H2>The Problem</H2>
        {PROBLEM.map((p, i) => (
          <p key={i} className="mt-3 leading-relaxed text-muted">
            {p}
          </p>
        ))}

        <H2>Task 1: {TASK1[0].h}</H2>
        {TASK1[0].body.map((p, i) => (
          <p key={i} className="mt-3 leading-relaxed text-muted">
            {p}
          </p>
        ))}

        <H2>Task 2: Two Builds on SuperDocs</H2>
        {TASK2.map((t) => (
          <div key={t.h}>
            <h3 className="mt-6 text-base font-semibold text-ink">{t.h}</h3>
            {t.body.map((p, i) => (
              <p key={i} className="mt-2 leading-relaxed text-muted">
                {p}
              </p>
            ))}
          </div>
        ))}

        <H2>Task 3: Use Cases</H2>
        {TASK3.map((p, i) => (
          <p key={i} className="mt-3 leading-relaxed text-muted">
            {p}
          </p>
        ))}

        <H2>Architecture</H2>
        <p className="mt-3 leading-relaxed text-muted">{ARCHITECTURE.lead}</p>

        <div className="mt-6 overflow-hidden rounded-2xl border border-border bg-surface shadow-[0_18px_50px_-30px_rgba(15,23,42,0.55)]">
          <div className="border-b border-border bg-gradient-to-br from-accent-soft to-surface px-6 py-4">
            <div className="text-[10px] font-semibold uppercase tracking-widest text-accent">
              System topology
            </div>
            <div className="mt-1 text-sm font-semibold text-ink">
              One machine interface into the whole flow
            </div>
          </div>

          <div className="space-y-3 px-6 py-6">
            {ARCHITECTURE.layers.map((layer, li) => (
              <div key={layer.h}>
                {li > 0 && (
                  <div className="flex justify-center py-1 text-accent">
                    <svg width="16" height="16" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5">
                      <path d="M9 0v14M4 10l5 5 5-5" />
                    </svg>
                  </div>
                )}
                <div className="rounded-xl border border-border bg-gradient-to-br from-white/80 to-surface-soft p-4 shadow-[0_8px_20px_-14px_rgba(15,23,42,0.35)]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-2">
                      <span className="flex h-6 w-6 items-center justify-center rounded-md bg-accent text-[10px] font-bold text-white">
                        {String(li + 1).padStart(2, "0")}
                      </span>
                      <span className="text-sm font-bold tracking-tight text-ink">{layer.h}</span>
                    </span>
                    <span className="rounded-full border border-accent/20 bg-accent-soft px-2.5 py-0.5 text-[10px] font-medium text-accent">
                      {layer.items.length} component{layer.items.length === 1 ? "" : "s"}
                    </span>
                  </div>
                  <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                    {layer.items.map((it) => (
                      <div key={it.name} className="rounded-lg border border-border bg-white/70 p-3">
                        <div className="text-sm font-semibold text-ink">{it.name}</div>
                        <div className="mt-0.5 text-xs text-muted">{it.note}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          {ARCHITECTURE.guarantees.map((g, gi) => (
            <div
              key={g.title}
              className="rounded-xl border border-border bg-gradient-to-br from-white/80 to-surface p-5 shadow-[0_10px_26px_-18px_rgba(15,23,42,0.4)]"
            >
              <div className="flex items-center gap-2.5">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-xs font-bold text-accent">
                  {String(gi + 1).padStart(2, "0")}
                </span>
                <h3 className="text-sm font-semibold text-ink">{g.title}</h3>
              </div>
              <p className="mt-2 text-sm leading-relaxed text-muted">{g.desc}</p>
            </div>
          ))}
        </div>

        <H2>Engineering Decisions</H2>
        {DECISIONS.map((d) => (
          <div key={d.title}>
            <h3 className="mt-5 text-base font-semibold text-ink">{d.title}</h3>
            <p className="mt-1.5 leading-relaxed text-muted">{d.body}</p>
          </div>
        ))}

        <H2>Verification</H2>
        {VERIFICATION.map((p, i) => (
          <p key={i} className="mt-3 leading-relaxed text-muted">
            {p}
          </p>
        ))}

        <H2>Limitations</H2>
        <ul className="mt-3 list-disc space-y-2 pl-5">
          {LIMITATIONS.map((l, i) => (
            <li key={i} className="leading-relaxed text-muted">
              {l}
            </li>
          ))}
        </ul>

        <div className="mt-12 border-t border-border pt-6 text-xs text-subtle">
          SuperDocs · Engineering Assessment · Single-page write-up
        </div>
      </main>
    </div>
  );
}
