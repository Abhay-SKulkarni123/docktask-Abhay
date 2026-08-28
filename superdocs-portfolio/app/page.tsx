import Badge from "@/components/ui/Badge";

const METRICS = [
  { value: "155", label: "Tests passing", sub: "keyless, regressions" },
  { value: "25", label: "API routes", sub: "OpenAPI verified" },
  { value: "14", label: "MCP tools", sub: "stdio transport" },
  { value: "5/5", label: "Floor behaviors", sub: "each with a test" },
];

/* ------------------------------------------------------------------ */
/* BUILD CARDS - each task as a case study                            */
/* ------------------------------------------------------------------ */

const BUILDS = [
  {
    num: "01",
    title: "Agentic Document Intelligence System",
    category: ["ENGINEERING", "HUMAN-IN-THE-LOOP"],
    tags: ["Task 1", "Core System"],
    pipeline: ["Understand", "Examine", "Stay Alive"],
    summary:
      "An orchestrator over a pile of documents that moves through visible stages, survives interruption, exposes a machine interface, and never fabricates evidence.",
    system:
      "Six visible stages (INGEST → EXTRACT → ANALYZE → REVIEW → COMMIT → COMPLETE) with per-document checkpoints. Evidence carries character offsets into source. A human gates every commit.",
    links: [
      { label: "Explore the build", href: "#overview" },
    ],
  },
  {
    num: "02",
    title: "SOP Training Packet",
    category: ["TASK 2", "GXP"],
    tags: ["Build 1", "SuperDocs"],
    summary:
      "Diffs controlled SOP revisions line by line and generates role-specific, delta-only training handouts with quizzes and attestation records.",
    system:
      "An operator handout and a supervisor handout differ in content, not just the title. Each pack ships a quiz, a read-and-understand attestation with the revision number, and PDF export per role.",
    pipeline: ["Diff", "Delta", "Role packet", "Attestation"],
    links: [{ label: "Run the live demo", href: "/task2" }],
  },
  {
    num: "03",
    title: "Report Writer MCP Skill",
    category: ["TASK 2", "AGENT SKILL"],
    tags: ["Build 2", "MCP"],
    summary:
      "An agent skill that turns any agent's research output into a structured, headed, exportable report.",
    system:
      "Topic-agnostic: it supplies the report-writing behavior, not any one industry's template. Exposes both MCP tools and REST endpoints, with deterministic or LLM-backed structuring.",
    pipeline: ["Research", "Structure", "Headings", "Export"],
    links: [{ label: "Run the live demo", href: "/task2" }],
  },
  {
    num: "04",
    title: "Use Cases & Buyers",
    category: ["TASK 3", "RESEARCH"],
    tags: ["10 cases"],
    summary:
      "Ten real-world use cases with named buyer companies. No one was contacted (market thinking, not outreach).",
    system:
      "Eight map to the Task 1 pipeline, two map directly to the Task 2 builds. Each case names a problem, a build, the buyers, and why they buy.",
    pipeline: ["Companies", "Buyer", "Why they buy"],
    links: [{ label: "See the write-up", href: "/writeup" }],
  },
];

/* ------------------------------------------------------------------ */
/* DATA - reused content                                              */
/* ------------------------------------------------------------------ */


const WHAT_I_BUILT = [
  {
    num: "01",
    title: "Ingest & understand",
    lead: "The system ingests a mixed-format pile and turns it into structured, evidence-linked facts.",
    points: [
      "Extracts text from txt, pdf, docx, md, html, csv, and json, validating MIME types on upload.",
      "LLM-backed analysis produces entities, claims, and summaries; a deterministic heuristic takes over when no key is set, so the pipeline always runs.",
      "Every claim links to an evidence record carrying a character offset into the source; the ground truth is always recoverable.",
    ],
  },
  {
    num: "02",
    title: "Examine against rules",
    lead: "User-defined rules are evaluated across the corpus to surface findings and conflicts.",
    points: [
      "Rules produce findings, each tied to evidence with offsets; a clean corpus honestly yields no findings.",
      "Contradictory statements are surfaced as conflicts, never silently resolved.",
      "A human resolves findings one by one; rejecting one does not discard the rest.",
    ],
  },
  {
    num: "03",
    title: "Produce a grounded deliverable",
    lead: "Results are committed to a single, idempotent deliverable where every claim traces to its source.",
    points: [
      "Each generated deliverable references evidence by offset, so reviewers can jump claim → excerpt.",
      "Re-runs update the existing deliverable rather than duplicating it.",
      "Offsets are stored as NULL when an excerpt cannot be located, because a wrong offset is worse than an admitted gap.",
    ],
  },
  {
    num: "04",
    title: "Stay alive as the pile grows",
    lead: "A file watcher keeps the system current without full re-runs.",
    points: [
      "New files trigger focused incremental updates through extraction, analysis, and conflict detection.",
      "Checksum deduplication prevents double-processing.",
      "The incremental-update test proves untouched sections stay byte-identical to the byte.",
    ],
  },
  {
    num: "05",
    title: "Gate every commit with a human",
    lead: "Runs pause in REVIEW; approval and resolution are explicit operations.",
    points: [
      "Approve / reject / resolve are first-class API operations and MCP tools.",
      "Rejecting one finding keeps the rest; the gate is granular, not all or nothing.",
    ],
  },
  {
    num: "06",
    title: "Expose it to a machine",
    lead: "The entire flow, including the human gate, is drivable by a program.",
    points: [
      "MCP server exposes 14 tools (create_run, upload_document, process_run, approve_run, list_findings, …) over stdio.",
      "Compatible with Claude Code and Cursor, so agent orchestration is first-class.",
    ],
  },
];

const PRINCIPLES = [
  {
    num: "01",
    title: "Evidence before inference",
    body: "Public claims and document facts are grounded in observable source material before an LLM or workflow turns them into conclusions.",
    detail: "In practice this means every fact the system outputs carries a character offset back to the document it came from. An LLM may propose, but the claim is only trusted once its evidence record, with the offset inside it, can be opened and read. When an excerpt cannot be located, the system stores NULL rather than inventing a location, because a fabricated anchor is worse than an admitted gap.",
  },
  {
    num: "02",
    title: "Human review is a boundary",
    body: "AI proposes. People approve consequential changes, qualification, claims, and real-world actions.",
    detail: "Runs pause in REVIEW and nothing is committed without an explicit approval. The gate is granular: a reviewer can accept one finding of a run and reject another without discarding the rest. Crucially, that boundary is also exposed to machines: approval and rejection are MCP tools, so a human decides even when a program drives the flow.",
  },
  {
    num: "03",
    title: "Deterministic where possible",
    body: "Structured data, explicit criteria, validation, and change records reduce silent failure and keep systems inspectable.",
    detail: "Every LLM-backed component degrades to a deterministic heuristic when no key is configured, so the full pipeline runs at zero cost and every test passes keyless. Rule evaluation, checksum dedup, and stage-state transitions are exact, not approximate, which is what lets the system prove untouched sections of a document stayed byte-identical between runs.",
  },
  {
    num: "04",
    title: "Ship the artifact",
    body: "A working deployment, repository, methodology, and demo are more useful than an abstract description of what could be built.",
    detail: "The portfolio leads with concrete artifacts (a passing test suite, documented API routes, a runnable stack, and a written write-up) rather than a feature wish-list. The goal is that any evaluator can verify the work directly: open the code, run the tests, or read the reasoning, without taking the author's word for it.",
  },
];

const PROOF = [
  { num: "01", label: "Task 1 · Agentic System", desc: "Agentic document intelligence: extraction, evidence grounding, rules, human gate. Open the deployed app to run a live analysis.", href: "https://docktask-abhay.vercel.app/", source: "https://github.com/Abhay-SKulkarni123/SuperDocs", external: true, sub: "Open the live app" },
  { num: "02", label: "Task 2 · Builds on SuperDocs", desc: "SOP training packet generator + report-writer skill. Run both live against the deployed API.", href: "/task2", external: false, newTab: true, sub: "Open the live demo", source: "https://github.com/Abhay-SKulkarni123/SuperDocs/tree/main/backend" },
  { num: "03", label: "Task 3 · Use Cases", desc: "Ten real-world use cases with named buyer companies, grounded in the system.", href: "/use-cases", external: false, sub: "Open the write-up" },
  { num: "04", label: "Task 4 · Submission", desc: "One-page write-up, architecture, and submission deliverables.", href: "https://github.com/Abhay-SKulkarni123/SuperDocs", external: true, sub: "Open the repo" },
];

/* ------------------------------------------------------------------ */
/* small layout helpers                                               */
/* ------------------------------------------------------------------ */

const Section = ({
  id,
  className = "",
  children,
}: {
  id?: string;
  className?: string;
  children: React.ReactNode;
}) => (
  <section id={id} className={`py-16 sm:py-20 ${className}`}>
    <div className="mx-auto max-w-6xl px-6">{children}</div>
  </section>
);

const SectionLabel = ({ children }: { children: React.ReactNode }) => (
  <div className="mb-2 text-xs font-semibold uppercase tracking-widest text-accent">
    {children}
  </div>
);

const SectionTitle = ({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) => (
  <h2
    className={`text-2xl font-bold tracking-tight text-ink sm:text-3xl ${className}`}
  >
    {children}
  </h2>
);

const SectionDesc = ({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) => (
  <p className={`mt-3 max-w-2xl text-base leading-relaxed text-muted ${className}`}>
    {children}
  </p>
);

const Card = ({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) => (
  <div
    className={`rounded-xl border border-white/70 bg-white/70 p-6 shadow-[0_10px_30px_-18px_rgba(15,23,42,0.35)] backdrop-blur-sm transition-transform duration-300 hover:-translate-y-0.5 hover:shadow-[0_22px_50px_-24px_rgba(37,99,235,0.4)] ${className}`}
  >
    {children}
  </div>
);

const Arrow = () => (
  <svg
    width="18"
    height="12"
    viewBox="0 0 18 12"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.5"
    className="shrink-0 text-subtle"
  >
    <path d="M0 6h14M11 2l4 4-4 4" />
  </svg>
);

/* ------------------------------------------------------------------ */
/* PAGE                                                                */
/* ------------------------------------------------------------------ */

export default function Home() {
  return (
    <>
      {/* ===================== HERO ===================== */}
      <section className="relative overflow-hidden border-b border-white/60 bg-white/40 py-20 backdrop-blur-md sm:py-28">
        <div className="mx-auto max-w-6xl px-6">
          <div className="mb-4 text-xs font-semibold uppercase tracking-widest text-accent">
            SuperDocs · Engineering Assessment · Build Portfolio
          </div>
          <h1 className="max-w-3xl text-4xl font-bold tracking-tight text-ink sm:text-5xl lg:text-6xl">
            I build systems
          </h1>
          <h1 className="max-w-3xl text-4xl font-bold tracking-tight text-ink sm:text-5xl lg:text-6xl">
            that make documents agree.
          </h1>
          <p className="mt-4 max-w-2xl text-lg leading-relaxed text-muted">
            A compact portfolio of the agentic document-intelligence system,
            the SuperDocs builds, and the research I shipped for the
            challenge, with grounding, evidence, and human review in one
            place.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <a
              href="#builds"
              className="inline-flex items-center gap-2 rounded-lg bg-ink px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-ink/90"
            >
              Explore the builds
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M7 3v8M3 7l4 4 4-4" />
              </svg>
            </a>
            <a
              href="/writeup"
              className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface-soft px-5 py-2.5 text-sm font-medium text-ink transition-colors hover:bg-surface"
            >
              Read the write-up
            </a>
          </div>
        </div>
      </section>

      {/* ===================== METRICS ===================== */}
      <section className="border-b border-white/60 bg-white/40 backdrop-blur-md">
        <div className="mx-auto grid max-w-6xl grid-cols-2 gap-px px-6 py-8 sm:grid-cols-4">
          {METRICS.map((m) => (
            <div key={m.label} className="px-2 py-2">
              <div className="bg-gradient-to-br from-ink to-accent-dark bg-clip-text text-3xl font-bold text-transparent">
                {m.value}
              </div>
              <div className="mt-1 text-sm font-medium text-muted">{m.label}</div>
              <div className="text-xs text-subtle">{m.sub}</div>
            </div>
          ))}
        </div>
      </section>

      {/* ===================== ONE-PAGE WRITE-UP CARD ===================== */}
      <Section id="writeup">
        <div className="rounded-2xl border border-accent/20 bg-gradient-to-br from-accent-soft to-surface p-8 sm:p-10">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="max-w-xl">
              <div className="text-xs font-semibold uppercase tracking-widest text-accent">
                Task 4
              </div>
              <h2 className="mt-2 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
                The one-page write-up
              </h2>
              <p className="mt-3 leading-relaxed text-muted">
                The whole project in a single page: the problem, all four
                tasks, engineering decisions, verification, and limitations,
                written to stand on its own.
              </p>
            </div>
            <a
              href="/writeup"
              className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-ink px-5 py-3 text-sm font-medium text-white transition-colors hover:bg-ink/90"
            >
              Read the write-up
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M7 3v8M3 7l4 4 4-4" />
              </svg>
            </a>
          </div>
        </div>
      </Section>

      {/* ===================== OVERVIEW ===================== */}
      <Section id="overview" className="border-t border-border">
        <SectionLabel>Overview</SectionLabel>
        <SectionTitle>The Challenge</SectionTitle>
        <SectionDesc>
          Four delivery tracks from the assessment: the agentic system, two
          builds on SuperDocs, use cases, and submission deliverables.
        </SectionDesc>

        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { num: "01", title: "Agentic Document Intelligence System", purpose: "An orchestrator over a pile of documents that moves through visible stages, survives interruption, exposes a machine interface, and never fabricates evidence." },
            { num: "02", title: "Builds on SuperDocs", purpose: "Two builds on top of the SuperDocs API/MCP: a SOP training packet generator and a report-writer MCP agent skill." },
            { num: "03", title: "Use Cases", purpose: "10 real-world use cases with named buyer companies across procurement, clinical, lending, compliance, and analyst teams." },
            { num: "04", title: "Submission Deliverables", purpose: "One-page write-up, demo video, architecture diagram, and four submission questions." },
          ].map((t) => (
            <Card key={t.num}>
              <div className="text-xs font-bold text-accent">Task {t.num}</div>
              <h3 className="mt-2 text-sm font-semibold text-ink">{t.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-muted">{t.purpose}</p>
            </Card>
          ))}
        </div>
      </Section>

      {/* ===================== BUILDS (case studies) ===================== */}
      <Section id="builds" className="border-t border-border">
        <SectionLabel>Selected Work</SectionLabel>
        <SectionTitle>Built for the brief.</SectionTitle>
        <SectionDesc>
          Designed to survive scrutiny. Each build is presented as a case
          study: what it does, how it flows, and where to go next.
        </SectionDesc>

        <div className="mt-10 space-y-4">
          {BUILDS.map((b) => (
            <div
              key={b.num}
              className="rounded-2xl border border-border bg-surface p-6 sm:p-8"
            >
              <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div className="max-w-3xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold text-accent">0{b.num} / BUILDS</span>
                    {b.category.map((c) => (
                      <Badge key={c} variant="accent">{c}</Badge>
                    ))}
                  </div>
                  <h3 className="mt-2 text-xl font-bold text-ink">{b.title}</h3>
                  <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">
                    {b.summary}
                  </p>
                  <p className="mt-2 max-w-2xl text-sm leading-relaxed text-subtle">
                    {b.system}
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap gap-2">
                  {b.tags.map((t) => (
                    <Badge key={t}>{t}</Badge>
                  ))}
                </div>
              </div>

              <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex flex-wrap items-center gap-1.5 text-xs font-medium text-muted">
                  {b.pipeline.map((p, i) => (
                    <span key={p} className="flex items-center gap-1.5">
                      <span>{p}</span>
                      {i < b.pipeline.length - 1 && <Arrow />}
                    </span>
                  ))}
                </div>
                <div className="flex flex-wrap gap-2">
                  {b.links.map((l) => (
                    <a
                      key={l.label}
                      href={l.href}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface-soft px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:bg-surface"
                    >
                      {l.label}
                    </a>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      </Section>

      {/* ===================== ARCHITECTURE AT A GLANCE ===================== */}
      <Section id="architecture" className="border-t border-border">
        <SectionLabel>Architecture</SectionLabel>
        <SectionTitle>At a glance</SectionTitle>
        <SectionDesc>
          FastAPI core, PostgreSQL + pgvector retrieval, React review UI, and
          an MCP server exposing the full flow, with a deterministic fallback
          that works with zero keys.
        </SectionDesc>

        <div className="mt-10 overflow-hidden rounded-2xl border border-border bg-surface">
          {/* Layer: Clients */}
          <div className="border-b border-dashed border-border px-6 py-5">
            <div className="text-[10px] font-semibold uppercase tracking-widest text-accent">
              Clients
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {[
                { name: "React Review UI", note: "8 tabs · stage stepper" },
                { name: "MCP Client", note: "Claude Code · Cursor (stdio)" },
                { name: "REST / OpenAPI", note: "25 routes" },
              ].map((c) => (
                <div key={c.name} className="flex-1 min-w-[160px] rounded-lg border border-accent/20 bg-accent-soft px-3 py-2.5">
                  <div className="text-sm font-semibold text-ink">{c.name}</div>
                  <div className="text-xs text-muted">{c.note}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Connector */}
          <div className="flex justify-center py-1 text-subtle">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M9 0v14M4 10l5 5 5-5" />
            </svg>
          </div>

          {/* Layer: API + Orchestration */}
          <div className="border-b border-dashed border-border px-6 py-5">
            <div className="text-[10px] font-semibold uppercase tracking-widest text-accent">
              API & Orchestration
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {[
                { name: "FastAPI Application", note: "CORS · health · logging" },
                { name: "Run Orchestrator", note: "atomic claim · stage progression" },
              ].map((c) => (
                <div key={c.name} className="rounded-lg border border-border bg-surface-soft px-3 py-2.5">
                  <div className="text-sm font-semibold text-ink">{c.name}</div>
                  <div className="text-xs text-muted">{c.note}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Connector */}
          <div className="flex justify-center py-1 text-subtle">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M9 0v14M4 10l5 5 5-5" />
            </svg>
          </div>

          {/* Layer: Services */}
          <div className="border-b border-dashed border-border px-6 py-5">
            <div className="text-[10px] font-semibold uppercase tracking-widest text-accent">
              Services
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {[
                { name: "LLM Service", note: "OpenAI + deterministic fallback" },
                { name: "Vector Store", note: "pgvector + keyword scoring" },
                { name: "Evaluation", note: "rules → findings" },
                { name: "MCP Server", note: "14 tools · stdio" },
              ].map((c) => (
                <div key={c.name} className="rounded-lg border border-border bg-surface px-3 py-2.5">
                  <div className="text-sm font-semibold text-ink">{c.name}</div>
                  <div className="text-xs text-muted">{c.note}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Layer: Cross-cutting */}
          <div className="border-b border-dashed border-border px-6 py-5">
            <div className="text-[10px] font-semibold uppercase tracking-widest text-accent">
              Cross-cutting
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {[
                { name: "Per-document checkpoints", note: "resume after kill" },
                { name: "File Watcher", note: "watchdog + polling fallback" },
                { name: "Evidence tracing", note: "offsets → findings → deliverable" },
                { name: "Cost & timing", note: "recorded per stage" },
              ].map((c) => (
                <div key={c.name} className="rounded-lg border border-dashed border-border bg-surface px-3 py-2.5">
                  <div className="text-sm font-semibold text-ink">{c.name}</div>
                  <div className="text-xs text-muted">{c.note}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Connector */}
          <div className="flex justify-center py-1 text-subtle">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M9 0v14M4 10l5 5 5-5" />
            </svg>
          </div>

          {/* Layer: Data */}
          <div className="px-6 py-5">
            <div className="text-[10px] font-semibold uppercase tracking-widest text-accent">
              Data
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              {[
                { name: "PostgreSQL 16", note: "7 models · Alembic migrations" },
                { name: "pgvector", note: "semantic search extension" },
                { name: "Local Filesystem", note: "uploads / directory" },
              ].map((c) => (
                <div key={c.name} className="rounded-lg border border-border bg-surface-soft px-3 py-2.5">
                  <div className="text-sm font-semibold text-ink">{c.name}</div>
                  <div className="text-xs text-muted">{c.note}</div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Architecture guarantees */}
        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          {[
            { title: "Concurrency", desc: "Atomic claim pattern: UPDATE with WHERE clause on status. Exactly one concurrent process wins. Tested with ThreadPoolExecutor." },
            { title: "Resume", desc: "Per-document checkpoints. Documents already extracted/analyzed are skipped on restart. No finished work is lost." },
            { title: "Error isolation", desc: "Failed runs don't corrupt other runs. Each run is an independent, guarded state machine." },
            { title: "Prompt injection", desc: "Documents treated as data, not commands. A dedicated regression test proves this." },
          ].map((item) => (
            <Card key={item.title}>
              <h3 className="text-sm font-semibold text-ink">{item.title}</h3>
              <p className="mt-1.5 text-sm text-muted">{item.desc}</p>
            </Card>
          ))}
        </div>
      </Section>

      {/* ===================== WHAT I BUILT ===================== */}
      <Section className="border-t border-border">
        <SectionLabel>How It Works</SectionLabel>
        <SectionTitle>What I Built</SectionTitle>
        <SectionDesc>
          The system owns a pile of related documents end to end: it
          understands them, examines them against rules, and stays alive as
          new documents arrive. Every claim traces to its source; a human
          gates every commit.
        </SectionDesc>

        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {WHAT_I_BUILT.map((item) => (
            <Card key={item.num} className="flex flex-col">
              <div className="flex items-center gap-2.5">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-xs font-bold text-accent">
                  {item.num}
                </span>
                <h3 className="text-sm font-semibold text-ink">{item.title}</h3>
              </div>
              <p className="mt-2 text-sm font-medium leading-relaxed text-ink">
                {item.lead}
              </p>
              <ul className="mt-2 space-y-1.5 text-sm leading-relaxed text-muted">
                {item.points.map((p) => (
                  <li key={p} className="flex items-start gap-2">
                    <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
                    {p}
                  </li>
                ))}
              </ul>
            </Card>
          ))}
        </div>
      </Section>

      {/* ===================== PRINCIPLES ===================== */}
      <Section id="principles" className="border-t border-border">
        <SectionLabel>Principles</SectionLabel>
        <SectionTitle>The common thread</SectionTitle>
        <SectionDesc>
          What holds across every build.
        </SectionDesc>
        <div className="mt-10 grid gap-4 lg:grid-cols-2">
          {PRINCIPLES.map((p) => (
            <Card key={p.num} className="flex flex-col">
              <div className="flex items-center gap-3">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-xs font-bold text-accent">
                  {p.num}
                </span>
                <h3 className="text-sm font-semibold text-ink">{p.title}</h3>
              </div>
              <p className="mt-3 text-sm font-medium leading-relaxed text-ink">
                {p.body}
              </p>
              <p className="mt-2 text-sm leading-relaxed text-muted">
                {p.detail}
              </p>
            </Card>
          ))}
        </div>
      </Section>

      {/* ===================== PROOF ===================== */}
      <Section id="proof" className="border-t border-border">
        <SectionLabel>Proof of Work</SectionLabel>
        <SectionTitle>Actual artifacts</SectionTitle>
        <SectionDesc>
          One artifact per delivery track. Open each to inspect the actual
          work.
        </SectionDesc>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {PROOF.map((item) => (
            <div
              key={item.label}
              className="group flex flex-col rounded-2xl border border-white/70 bg-white/70 p-6 shadow-[0_10px_30px_-18px_rgba(15,23,42,0.35)] backdrop-blur-sm transition-all hover:-translate-y-0.5 hover:border-accent/40 hover:shadow-[0_22px_50px_-24px_rgba(37,99,235,0.4)]"
            >
              <a
                href={item.href}
                target={item.external || item.newTab ? "_blank" : undefined}
                rel={item.external || item.newTab ? "noopener noreferrer" : undefined}
                className="flex flex-1 flex-col"
              >
                <div className="flex items-center justify-between">
                  <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent-soft text-sm font-bold text-accent">
                    {item.num}
                  </span>
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-accent/20 bg-accent-soft px-2.5 py-0.5 text-[10px] font-medium text-accent">
                    Link
                  </span>
                </div>
                <h3 className="mt-4 text-sm font-semibold text-ink">{item.label}</h3>
                <p className="mt-2 flex-1 text-xs leading-relaxed text-muted">
                  {item.desc}
                </p>
                <span className="mt-4 inline-flex items-center justify-between gap-1.5 text-xs font-medium text-accent">
                  <span>{item.sub}</span>
                  <svg width="12" height="12" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="transition-transform group-hover:translate-x-0.5">
                    <path d="M4 10L10 4M10 4H5M10 4V9" />
                  </svg>
                </span>
              </a>
              {item.source && (
                <a
                  href={item.source}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-3 inline-flex items-center gap-1.5 border-t border-border pt-3 text-[11px] font-medium text-muted transition-colors hover:text-accent"
                >
                  <svg width="11" height="11" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                    <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z" />
                  </svg>
                  Source · GitHub
                </a>
              )}
            </div>
          ))}
        </div>
      </Section>

      {/* ===================== FOOTER CTA ===================== */}
      <section className="border-t border-white/60 bg-white/40 py-16 backdrop-blur-md sm:py-20">
        <div className="mx-auto max-w-6xl px-6 text-center">
          <SectionTitle>Built for the SuperDocs Engineering Assessment</SectionTitle>
          <SectionDesc className="mx-auto">
            Agentic document intelligence with LLM integration, evidence
            grounding, human-in-the-loop review, and a machine interface.
          </SectionDesc>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <a href="/writeup" className="inline-flex items-center gap-2 rounded-lg bg-ink px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-ink/90">
              Read the write-up
            </a>
            <a href="#builds" className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface-soft px-5 py-2.5 text-sm font-medium text-ink transition-colors hover:bg-surface">
              Explore the builds
            </a>
          </div>
        </div>
      </section>
    </>
  );
}
