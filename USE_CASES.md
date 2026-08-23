# Task 3 — Where SuperDocs Sells

Ten real-world use cases, each with named companies that would plausibly buy.
No one was contacted (per task rules); this is market thinking, not outreach.

---

## 1. Vendor Contract Amendment Reconciliation
**Problem:** Procurement teams hold master agreements plus amendments plus
invoices that disagree on pricing, terms, and renewal dates.
**Build:** Ingest the pile, extract commercial terms, surface disagreements,
produce a grounded contract register.
**Buyers:** Siemens procurement, Tata Consultancy Services vendor management,
Flipkart sourcing, mid-market manufacturers using SAP Ariba.
**Why they buy:** Contract leakage (paying against superseded terms) is a
measurable, recurring loss.

## 2. Clinical Trial Document Reconciliation
**Problem:** Trial master files (protocols, amendments, IRB approvals, site
logs) must agree; discrepancies delay audits.
**Build:** Register of protocol versions vs. site-level approvals with
conflict surfacing before sponsor audits.
**Buyers:** IQVIA, Parexel, Syngene (Bangalore), hospital research offices.
**Why they buy:** FDA/EMA 483 findings over TMF inconsistencies are common
and expensive.

## 3. Loan File Quality Control
**Problem:** Mortgage/MSME loan files (applications, KYC, valuations,
sanction letters) contain mismatches that underwriting catches late.
**Build:** Pre-sanction consistency check with findings routed to a human
underwriter.
**Buyers:** HDFC Bank, Bajaj Finserv, Lendingkart, credit unions.
**Why they buy:** Faster turnaround with an audit trail beats headcount.

## 4. Insurance Claims File Assembly
**Problem:** Adjusters assemble claims from FNOL forms, police reports,
repair estimates, and medical records; contradictions surface after payout.
**Build:** Grounded claim brief with every figure traced to its source
document.
**Buyers:** ICICI Lombard, Allianz claims ops, Lemonade-style insurtechs,
TPAs like Medi Assist.
**Why they buy:** Fraud and leakage detection with human-in-the-loop review.

## 5. RFP Response Compliance Checking
**Problem:** Bid teams must prove their proposal answers every mandatory
requirement; missed clauses disqualify bids.
**Build:** Upload the RFP as the rule set, the draft proposal as the source;
findings show exactly which requirement is unaddressed and where.
**Buyers:** Accenture Federal, L&T proposal teams, IT services bid desks.
**Why they buy:** One saved disqualification pays for years of tooling.

## 6. SOP Revision Training Packets (GxP manufacturing)
**Problem:** When a controlled SOP is revised, every affected operator needs
delta-only training with attestation records.
**Build:** This is my assigned Task 2 build — revision diff, role-specific
handouts, quiz, attestation, PDF export with revision header.
**Buyers:** Pharma sites (Sun Pharma, Dr. Reddy's, Biocon), medical device
plants, food manufacturers under FSSAI/HACCP.
**Why they buy:** Audit findings for untrained operators are among the most
common 483 observations.

## 7. Policy & Procedure Drift Detection
**Problem:** Large organizations accumulate HR/IT/security policies that
quietly contradict each other after years of edits.
**Build:** Periodic re-runs over the policy corpus; conflicts surfaced, not
silently resolved; human gate approves corrections.
**Buyers:** Big-4 internal ops, banks' compliance departments, government
departments.
**Why they buy:** Regulators ask "which policy governs?" — the answer must
be one document, provably.

## 8. Due Diligence Data Room Briefing
**Problem:** M&A teams read hundreds of data-room documents to build a
risk brief under deadline.
**Build:** Ingest the room, produce a grounded brief: every claim cites the
document and location; conflicts between disclosures flagged.
**Buyers:** Boutique M&A advisory firms, corporate development teams at
Tata Group companies, PE analysts.
**Why they buy:** Analyst-weeks compressed to analyst-days with citations
they can defend.

## 9. Regulatory Change Impact Assessment
**Problem:** When a regulation updates (e.g., GDPR → DPDP Act), firms must
find every internal document affected.
**Build:** New regulation as a rule set; corpus checked in stages; findings
point to exact clauses needing revision.
**Buyers:** Compliance consultancies (Deloitte risk), fintechs, health-tech
companies.
**Why they buy:** Deadline-driven, high-stakes, and currently manual.

## 10. Research-to-Report Pipeline for Analyst Teams
**Problem:** Research agents finish with good answers buried in chat text;
nothing generic turns that into a client-ready document.
**Build:** This is my second assigned Task 2 build — an MCP "report writer"
skill that structures any agent's research into a headed, exportable report.
**Buyers:** Equity research boutiques, consulting firms, market-intelligence
teams (Gartner-adjacent niche players), think tanks.
**Why they buy:** Their analysts already use AI agents; the last mile to a
deliverable is the gap.

---

## Pattern Across All Ten
Every case shares the same shape: **a pile of related documents that must
agree, rules someone cares about, a human who must approve, and a deliverable
where every claim must trace to its source.** That is exactly the system
built in Task 1 — the use cases are configurations of it, not rewrites.