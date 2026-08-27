# What I Built

An agentic document intelligence system that owns a pile of related documents end to end: it ingests them, extracts facts with character-level evidence tracing, evaluates them against user-defined rules, and produces grounded deliverables where every claim links to its source. A human gates every commit. A machine can drive the whole flow over MCP.

## The Problem

Organizations run on piles of documents that describe the same reality and never quite agree. Vendor contracts have amendments that supersede pricing. Loan files have KYC forms that contradict sanction letters. Clinical protocols drift from site-level approvals. The pile never stops growing, and the disagreements are where the risk lives.

The system finds those disagreements, surfaces them as conflicts, and never silently resolves them. When new documents arrive, it produces focused updates — not full re-runs — and can prove that untouched sections stayed exactly as they were.

## Task 1 — The Agentic System

Built with Python/FastAPI on the backend, PostgreSQL with pgvector for retrieval, React for the review interface, and an MCP server exposing the full flow to any compatible client.

The pipeline moves through six visible stages (INGEST → EXTRACT → ANALYZE → REVIEW → COMMIT → COMPLETE) with per-document checkpoints. Kill the process mid-run and resume picks up at the next unprocessed document. No finished work is lost.

Evidence extraction produces character offsets into source text. When an excerpt cannot be located, offsets are stored as NULL rather than fabricated — a wrong offset is worse than an admitted gap.

Rule evaluation checks documents against user-defined compliance rules and produces findings, each linked to evidence. A human resolves findings item by item; rejecting one does not discard the rest.

The file watcher (watchdog with polling fallback) detects new arrivals, processes them through extraction and analysis, runs conflict detection against existing documents, and regenerates the deliverable incrementally. Checksum deduplication prevents double-processing.

The MCP server exposes 14 tools including create_run, upload_document, process_run, approve_run, reject_run, list_findings, resolve_finding, generate_deliverable, and evaluate_rules. The entire flow — including the human gate — is drivable by a program.

## Task 2 — Two Builds on SuperDocs

**SOP Training Packet** — Diffs controlled SOP revisions line by line, extracts what actually changed, and generates role-specific delta-only handouts. An operator handout and a supervisor handout differ in content, not just the title. Each pack includes a quiz, a read-and-understand attestation form with the revision number in the header, and references to relevant procedure diagrams. Exports as PDF per role through the SuperDocs API.

**Report Writer MCP Skill** — An agent skill packaged to the Agent Skills spec. Takes any agent's research output from a conversation and structures it into a headed, exportable report using deterministic heuristics or LLM-backed structuring when available. Topic-agnostic: it supplies the report-writing behavior, not any one industry's template. Exposes both MCP tools and REST endpoints.

## Task 3 — Use Cases

Ten real-world use cases with named buyers across procurement (Siemens, TCS, Flipkart), clinical trials (IQVIA, Parexel), banking (HDFC Bank, Bajaj Finserv), insurance (ICICI Lombard, Allianz), RFP compliance (Accenture Federal, L&T), pharma manufacturing (Sun Pharma, Dr. Reddy's, Biocon), policy management, M&A due diligence, regulatory compliance, and analyst research. Each grounded in the actual system capabilities: eight map to the Task 1 pipeline, two map directly to the Task 2 builds.

## Engineering Decisions

**Deterministic fallback over mock.** Every LLM-backed component degrades to a real heuristic implementation when no API key is set. The system works on a fresh clone with zero cost. Tests run without spending money — the full suite of 155 tests passes with `OPENAI_API_KEY=""`.

**NULL offsets over fabricated ones.** When an excerpt cannot be located in source text, the system stores NULL rather than guessing. Grounded claims require honest evidence; a fabricated offset is a worse failure than an admitted gap.

**Atomic claim over application locks.** Concurrent runs are isolated at the database level via atomic `UPDATE ... WHERE status IN (PENDING, FAILED)`. No application-level locks. Two runs at the same time stay two runs.

**Checkpoint per document, not per run.** Each document is checkpointed after extraction and after analysis. Kill mid-run and resume skips completed documents. The incremental update test proves untouched sections stay byte-identical.

## Verification

155 tests pass without live API keys. The test suite covers: kill-and-resume, concurrent runs (two runs and same-run twice), prompt injection, byte-proof incremental updates, no-findings clean corpus, evidence offset accuracy, MCP dispatch, LLM fallback, and both Task 2 builds. A live E2E smoke test passed over HTTP.

## Limitations

The SuperDocs public API endpoints are inferred from the task document, not verified with a live key. The export path in both Task 2 builds is wired but unverified against the live service. This is assumption A3 in the project log.

Conflict detection uses value-equality heuristics rather than LLM-assisted reasoning. It catches factual contradictions (different values for the same field) but not semantic disagreements (two statements that mean different things using different words).

Stage timings are always recorded. Token counts and estimated cost exist on the data model but are not populated by the orchestrator — they require integration work with the LLM client's usage response. This is a known gap, documented in the progress log.

The file watcher registry is in-memory. Active watchers do not survive a server restart. Checksum deduplication prevents double-processing on re-start, so the system degrades safely rather than duplicating work.
