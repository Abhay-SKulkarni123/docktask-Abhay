import Link from "next/link";

const CASES = [
  {
    n: 1,
    title: "Vendor Contract Amendment Reconciliation",
    problem: "Procurement teams hold master agreements plus amendments plus invoices that disagree on pricing, terms, and renewal dates.",
    build: "Ingest the pile, extract commercial terms, surface disagreements, and produce a grounded contract register.",
    buyers: "Siemens, Tata Consultancy Services, Flipkart, mid-market SAP Ariba shops",
    why: "Contract leakage (paying against superseded terms) is a measurable, recurring loss.",
  },
  {
    n: 2,
    title: "Clinical Trial Document Reconciliation",
    problem: "Trial master files (protocols, amendments, IRB approvals, site logs) must agree; discrepancies delay audits.",
    build: "A register of protocol versions vs. site-level approvals with conflict surfacing before sponsor audits.",
    buyers: "IQVIA, Parexel, Syngene, hospital research offices",
    why: "FDA/EMA 483 findings over TMF inconsistencies are common and expensive.",
  },
  {
    n: 3,
    title: "Loan File Quality Control",
    problem: "Mortgage and MSME loan files contain mismatches that underwriting catches late.",
    build: "A pre-sanction consistency check with findings routed to a human underwriter.",
    buyers: "HDFC Bank, Bajaj Finserv, Lendingkart, credit unions",
    why: "Faster turnaround with an audit trail beats headcount.",
  },
  {
    n: 4,
    title: "Insurance Claims File Assembly",
    problem: "Adjusters assemble claims from FNOL forms, police reports, repair estimates, and medical records; contradictions surface after payout.",
    build: "A grounded claim brief with every figure traced to its source document.",
    buyers: "ICICI Lombard, Allianz, Lemonade-style insurtechs, TPAs like Medi Assist",
    why: "Fraud and leakage detection with human-in-the-loop review.",
  },
  {
    n: 5,
    title: "RFP Response Compliance Checking",
    problem: "Bid teams must prove their proposal answers every mandatory requirement; missed clauses disqualify bids.",
    build: "Upload the RFP as the rule set and the draft proposal as the source; findings show exactly which requirement is unaddressed.",
    buyers: "Accenture Federal, L&T proposal teams, IT services bid desks",
    why: "One saved disqualification pays for years of tooling.",
  },
  {
    n: 6,
    title: "SOP Revision Training Packets (GxP manufacturing)",
    problem: "When a controlled SOP is revised, every affected operator needs delta-only training with attestation records.",
    build: "The Task 2 build: revision diff, role-specific handouts, quiz, attestation, and PDF export with revision header.",
    buyers: "Sun Pharma, Dr. Reddy's, Biocon, medical device plants, FSSAI/HACCP food makers",
    why: "Audit findings for untrained operators rank among the most common 483 observations.",
  },
  {
    n: 7,
    title: "Policy & Procedure Drift Detection",
    problem: "Large organizations accumulate HR/IT/security policies that quietly contradict each other after years of edits.",
    build: "Periodic re-runs over the policy corpus; conflicts surfaced, not silently resolved; a human gate approves corrections.",
    buyers: "Big-4 internal ops, bank compliance departments, government departments",
    why: "Regulators ask which policy governs. The answer must be one document, provably.",
  },
  {
    n: 8,
    title: "Due Diligence Data Room Briefing",
    problem: "M&A teams read hundreds of data-room documents to build a risk brief under deadline.",
    build: "Ingest the room and produce a grounded brief where every claim cites the document and location; conflicts flagged.",
    buyers: "Boutique M&A advisory firms, corporate development teams, PE analysts",
    why: "Analyst-weeks compressed to analyst-days, with citations they can defend.",
  },
  {
    n: 9,
    title: "Regulatory Change Impact Assessment",
    problem: "When a regulation updates, firms must find every internal document affected.",
    build: "New regulation as a rule set; the corpus checked in stages; findings point to the exact clauses needing revision.",
    buyers: "Compliance consultancies (Deloitte risk), fintechs, health-tech companies",
    why: "Deadline-driven, high-stakes, and currently manual.",
  },
  {
    n: 10,
    title: "Research-to-Report Pipeline for Analyst Teams",
    problem: "Research agents finish with good answers buried in chat text; nothing generic turns that into a client-ready document.",
    build: "The Task 2 build: an MCP report-writer skill that structures any agent's research into a headed, exportable report.",
    buyers: "Equity research boutiques, consulting firms, market-intelligence teams, think tanks",
    why: "Their analysts already use AI agents; the last mile to a deliverable is the gap.",
  },
];

export default function UseCasesPage() {
  return (
    <div className="min-h-full">
      <header className="relative overflow-hidden border-b border-white/60 bg-white/40 py-14 backdrop-blur-md">
        <div className="mx-auto max-w-5xl px-6">
          <Link
            href="/"
            className="mb-5 inline-flex items-center gap-1.5 text-xs font-medium text-muted transition-colors hover:text-ink"
          >
            <svg width="12" height="12" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M10 4L4 10M4 4l6 6" />
            </svg>
            Back to portfolio
          </Link>
          <div className="mb-2 text-xs font-semibold uppercase tracking-widest text-accent">
            Task 3 · Use Cases
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">
            Where SuperDocs sells
          </h1>
          <p className="mt-3 max-w-2xl text-base leading-relaxed text-muted">
            Ten real-world use cases, each with named buyer companies. No one
            was contacted; this is market thinking, not outreach.
          </p>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-12">
        <div className="grid gap-4 lg:grid-cols-2">
          {CASES.map((c) => (
            <article
              key={c.n}
              className="rounded-2xl border border-white/70 bg-white/70 p-6 shadow-[0_10px_30px_-18px_rgba(15,23,42,0.35)] backdrop-blur-sm"
            >
              <div className="flex items-center gap-2.5">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-xs font-bold text-accent">
                  {c.n}
                </span>
                <h2 className="text-sm font-semibold text-ink">{c.title}</h2>
              </div>
              <dl className="mt-4 space-y-2.5 text-xs leading-relaxed text-muted">
                <div>
                  <dt className="font-semibold uppercase tracking-wider text-subtle">Problem</dt>
                  <dd className="mt-0.5">{c.problem}</dd>
                </div>
                <div>
                  <dt className="font-semibold uppercase tracking-wider text-subtle">Build</dt>
                  <dd className="mt-0.5">{c.build}</dd>
                </div>
                <div>
                  <dt className="font-semibold uppercase tracking-wider text-subtle">Buyers</dt>
                  <dd className="mt-0.5 text-ink">{c.buyers}</dd>
                </div>
                <div>
                  <dt className="font-semibold uppercase tracking-wider text-subtle">Why they buy</dt>
                  <dd className="mt-0.5">{c.why}</dd>
                </div>
              </dl>
            </article>
          ))}
        </div>

        <div className="mt-10 rounded-2xl border border-accent/20 bg-accent-soft p-6">
          <h2 className="text-sm font-semibold text-ink">The pattern across all ten</h2>
          <p className="mt-2 text-sm leading-relaxed text-muted">
            Every case shares the same shape: a pile of related documents that
            must agree, rules someone cares about, a human who must approve,
            and a deliverable where every claim must trace to its source. That
            is exactly the system built in Task 1. The use cases are
            configurations of it, not rewrites.
          </p>
        </div>
      </main>
    </div>
  );
}
