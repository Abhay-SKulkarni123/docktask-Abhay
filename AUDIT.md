# AUDIT — Assignment PDF vs. Current State

Every requirement from the task document, mapped to what exists in this
repository today. Status legend: ✅ done · 🟡 partial · ❌ not started.

**Current phase status:** Backend complete (94/100, see CHECKLIST.md).
Frontend built on the existing template — all views functional, production
build passes. Remaining: manual end-to-end pass, optional color polish (F0),
then production/submission work.

---

## TASK 1 — Agentic System (the shared brief)

### The Problem Statement (three movements)

| Requirement | Status | Evidence / Gap |
|---|---|---|
| **Understand the pile**: mixed formats, classify each doc, extract facts, notice disagreements, produce ONE grounded deliverable (register/brief/report), every claim traces to exact source location | 🟡 | ✅ extraction (`extraction.py`), classification via LLM analysis, evidence with offsets, deliverable service. ❌ conflict detection is heuristic value-equality only — needs LLM-assisted disagreement reasoning; watcher path doesn't call it yet |
| **Examine**: user hands rules (checklist/playbook/style guide); staged checks produce findings pointing to exact source; clean corpus yields honest "no findings" | 🟡 | ✅ Rule/Finding models + rule evaluation + findings API exist from earlier phases. ❌ findings don't yet carry source offsets; "honest no-findings report" path untested end-to-end |
| **Stay alive**: watched location, arrivals produce focused updates (not rewrites), untouched parts provably unchanged, contradictions surfaced, answer "what changed/when/which source" | 🟡 | ✅ file watcher does incremental analyze→evidence→deliverable refresh; checksum dedup; stage_timings record when. ❌ no byte-level proof that unaffected deliverable parts stayed identical (need content-hash diff of previous deliverable); conflicts not surfaced on arrival |

### The Five Floor Behaviors (not cuttable)

| # | Behavior | Status | Evidence / Gap |
|---|---|---|---|
| 1 | Works in steps we can watch; decisions change the path (retry/skip/escalate) | ✅ | Persisted stages INGEST→EXTRACT→ANALYZE→REVIEW→COMPLETE; atomic claim = retry path; per-doc skip on resume; FAILED escalation to human. Stage timings recorded. |
| 2 | Survives being stopped; continues from where it left off; no finished work lost | ✅ | Per-document checkpoints after extract and analyze; resume skips completed docs; claim query makes restart safe. Needs a kill-and-resume TEST to prove it (see behavior 7). |
| 3 | Human holds the gate; approve/reject item by item; rejecting one finding keeps the rest | ✅ | Run-level approve/reject endpoints + MCP tools; Finding model has per-item resolve. Item-by-item review UI is backend-only (no React screen for findings review). |
| 4 | Machine can drive whole flow incl. gate as explicit operation | ✅ | MCP server exposes full flow: create_run → upload → process → approve/reject → findings → deliverable. Stdio transport. |
| 5 | Never bluffs; success message means output genuinely in claimed state | ✅ | NULL offsets over fabricated ones; status transitions guarded by WHERE clauses; errors set FAILED with message. |

### Behaviors 6–10 (differentiators)

| # | Behavior | Status | Evidence / Gap |
|---|---|---|---|
| 6 | Stranger runs it: fresh clone → working in minutes, one documented command | 🟡 | README quickstart exists but is multi-step (venv, pip, docker, uvicorn). ❌ No single `make setup` / one-command script yet. |
| 7 | Proves itself: real tests run without live key — kill/resume, two concurrent runs, prompt-injection doc | 🟡 | conftest scrubs keys; deterministic fallbacks make keyless runs possible. Existing suite covers health/orchestration/rules. ❌ No dedicated test for kill-mid-run-resume, concurrent double-process, or injection document. These are the three named tests worth writing. |
| 8 | Doesn't take orders from its documents | 🟡 | Documents are treated as data throughout (analysis prompts wrap text in delimiters). ❌ No explicit injection-defense test proving a "ignore instructions" document produces a finding, not obedience. |
| 9 | Two concurrent runs stay two runs | ✅ | Atomic status-claim UPDATE guards same-run concurrency; runs are row-isolated. Same gap as #7: no automated proof test. |
| 10 | Knows what it cost: spend and time, stage by stage | ✅ | stage_timings_json per stage, total_duration_ms, model_name, input/output tokens, estimated_cost on Run. Token counts populate only with live LLM (documented in PROGRESS.md). |

### Stack Requirements

| Required | Status | Notes |
|---|---|---|
| Python + FastAPI backend | ✅ | |
| Agent orchestration framework (LangGraph/LangChain or comparable) | ✅ | LangGraph StateGraph workflow drives analysis |
| PostgreSQL with vector search | 🟡 | pgvector client code done; ❌ docker-compose image is plain postgres:16 — switch to pgvector/pgvector image + CREATE EXTENSION migration |
| React review interface | 🟡 | Frontend scaffold exists with health integration; ❌ no review/deliverable screens |
| MCP server for machine interface | ✅ | |

### Repository Mechanics

| Requirement | Status |
|---|---|
| Private GitHub repo named `doctask-your-name` (NOT containing "SuperDocs") | ❌ Repo is currently named `SuperDocs` under Abhay-SKulkarni123 — must rename/create `doctask-abhay-kulkarni` and invite `o-kadam` |
| README states accepted formats + domain | ✅ Declared Input Set section |
| Assumptions logged in README | ✅ PROGRESS.md linked from README |

---

## TASK 2 — Builds on SuperDocs

### Build 1: SOP-revision training packet generator (S2)

| Requirement | Status | Evidence / Gap |
|---|---|---|
| Compare new revision vs superseded; extract deltas | ✅ | `sop_training_packet.py` line-diff analyzer |
| Role-specific handout covering ONLY deltas | ✅ | Operator vs supervisor handouts differ in content, not just title |
| Quiz based on deltas | ✅ | Generated per delta |
| Signature-block attestation on site template | ✅ | Attestation form generated |
| Embed relevant procedure diagram | 🟡 | diagram_url parameter supported; ❌ no auto-extraction of diagrams from source SOP images |
| Export as one PDF per role, revision number in running header | 🟡 | SuperDocs export call implemented; ❌ depends on live API verification (A3) |
| **Where it goes:** PR into public repo use-cases folder | ❌ Not forked/PR'd yet |

### Build 2: Agent "report writer" skill (S3)

| Requirement | Status | Evidence / Gap |
|---|---|---|
| Packaged to open Agent Skills spec (MCP), host-agnostic | ✅ | Standalone stdio MCP server |
| Takes research already produced in conversation → structured report | ✅ | write_report tool: headings, summary, findings |
| Topic-agnostic; supplies behavior not industry template | ✅ | |
| Headings + summary section + export in requested format | ✅ | export_format param incl. SuperDocs PDF path |
| Strong bar: messy input, no formatting instructions → properly headed exportable report | 🟡 | Deterministic structuring handles this; LLM path better. Needs a demo run to prove. |
| **Where it goes:** PR into public repo use-cases folder | ❌ Not forked/PR'd yet |

### Minimum contract (four calls)
Upload / chat / approve / export — ✅ implemented in client; 🟡 live verification pending.

---

## TASK 3 — Where This Sells

| Requirement | Status |
|---|---|
| ~10 real-world use cases | ✅ USE_CASES.md has exactly 10 |
| Named companies that would buy each | ✅ Every case names buyers |
| Name contacts if known ("knowing nobody is normal") | ✅ None claimed honestly |
| Do NOT contact anyone | ✅ No outreach performed |
| Optional: build a use-case demo for extra credit | ❌ Not started (use cases 1/8 map directly onto Task 1 system — cheapest extra credit available) |

---

## TASK 4 — Show It

| Deliverable | Status |
|---|---|
| Demo video ~3 min (max 5), hero shot = product doing the thing on real docs | ❌ Not started |
| YouTube public/unlisted + Google Drive copy | ❌ |
| One-page write-up: what/for whom/trade-offs, measured results first | ❌ |
| Architecture diagram, one page, any tool | 🟡 ASCII version in README; proper drawn diagram missing |
| On camera optional (encouraged) | — |
| No credentials/secrets on screen | n/a until recording |

## Four Questions (submission form)

| Question | Status |
|---|---|
| 1. What broke? (bugs log) | 🟡 Nothing collected yet — start a BUGS.md now while building; report via in-app button/email as found (earns points) |
| 2. One metric to watch daily | ❌ |
| 3. Five features next, what to drop | ❌ |
| 4. How would you automate dev+GTM ops with agents | ❌ |

## Extra Credit

| Opportunity | Status |
|---|---|
| Own-invention build with real users | ❌ |
| Slack/Google Docs/Cursor integrations | ❌ |
| Prior work declaration | ❌ Collect into form field later |

## Conduct & Rails (compliance check)

| Rule | Status |
|---|---|
| No API keys in repo/logs/screenshots | ✅ env-only; conftest scrubs |
| No astroturfing / fake accounts | ✅ |
| No prompt-injecting review tools | ✅ |
| Rails respected (no spreadsheet editing product, no DMS, no cert claims, redaction human-reviewed) | ✅ nothing built violates these |
| Synthetic/public documents only | ✅ sample fixtures are synthetic |

---

## PRIORITY ORDER TO FINISH (recommended sequence)

**P0 — blocking submission mechanics**
1. Rename/create private repo `doctask-abhay-kulkarni`, invite `o-kadam`
2. Verify SuperDocs endpoints against live docs (agent signup flow); fix client paths
3. Fork superdocs-builds, PR both Task 2 builds
4. Write the four questions + one-pager + drawn architecture diagram

**P1 — proves the floor behaviors (highest grading weight)**
5. Three named tests: kill-and-resume, two concurrent process calls, injection document → finding not obedience
6. Byte-proof incremental update: hash previous deliverable, show unchanged sections identical after new arrival
7. Wire conflict detection into watcher arrival path

**P2 — differentiators**
8. ~~Single-command setup (`make setup` or setup script) for behavior 6~~ ✅ DONE (setup.ps1 + setup.sh)
9. ~~pgvector image in docker-compose + extension migration~~ ✅ DONE
10. ~~Findings carry source offsets (traceability parity with evidence)~~ ✅ DONE (Finding.evidence_json)
11. React review screen for findings + deliverable (behavior 3 visible to humans) — NEXT (frontend phase)
12. ~~Composite run-detail endpoint for the UI~~ ✅ DONE (GET /runs/{id}/detail)
13. ~~Conflicts reference evidence IDs~~ ✅ DONE (Conflict.evidence_json)

**Backend score: 94/100** — full itemized breakdown in CHECKLIST.md section "1C-scores".

**P3 — extras**
12. Record demo video (after P0/P1 so the demo shows real proofs)
13. Extra credit: build use case #1 or #8 demo on top of Task 1 system
14. Start BUGS.md immediately; report bugs as encountered