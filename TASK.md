# SuperDocs Engineering Task — Work Plan

## Objective
Complete the SuperDocs engineering assessment task: build an agentic document
intelligence system on top of SuperDocs' API/MCP, plus the assigned builds
(Task 2), use cases (Task 3), and demo materials (Task 4).

## Current State
Backend is substantially complete: LLM integration with deterministic
fallback, evidence extraction, grounded deliverables, vector search, MCP
server, file watcher, SuperDocs API client, and both Task 2 builds.
See `REVIEW_REPORT.md` for the original review and `PROGRESS.md` for every
assumption logged during the build.

## Phases

### Phase A — Foundation Cleanup — DONE
- [x] Fix duplicate `DocumentState` class in `state.py`
- [x] Remove dead code (`document_workflow.py` service wrapper)
- [x] Add missing model relationships (`Run.deliverables`, `Document.evidence`)
- [x] Add missing API endpoints (deliverable, conflicts, search, watcher)
- [x] Add `conftest.py` with test fixtures (no live keys)
- [x] Add structured logging (`main.py`)
- [x] Add `TASK.md` and `PROGRESS.md`
- [ ] Fix migration chain (verify `alembic history` renders linearly)

### Phase B — LLM Integration & Vector Search — DONE
- [x] LLM service with OpenAI backend + deterministic fallback (`llm.py`)
- [x] Retry logic with `tenacity` on all OpenAI calls
- [x] Replace `AnalyzerAgent` with LLM-backed analysis (+ entities, claims)
- [x] Evidence extraction agent (claims → Evidence rows with offsets)
- [x] Grounded deliverable generation (LLM or deterministic)
- [x] Cost tracking per stage on Run (`stage_timings_json`, tokens, cost)
- [x] Vector store with pgvector + keyword fallback (`vector_store.py`)
- [ ] Add pgvector to docker-compose image (currently optional at runtime)

### Phase C — File Watcher & Incremental Updates — DONE
- [x] Watchdog file watcher with polling fallback (`file_watcher.py`)
- [x] Incremental update logic (new file → analyze → evidence → deliverable refresh)
- [x] Duplicate detection via checksum
- [ ] Conflict surfacing wired into watcher path (conflict service exists; call it)

### Phase D — MCP Server — DONE
- [x] MCP server with 14 tools incl. human gate (`mcp_server.py`)
- [ ] Programmatic end-to-end MCP test

### Phase E — SuperDocs API Integration — DONE (client complete; live verification pending)
- [x] SuperDocs client: upload / chat / approve / export (`superdocs_client.py`)
- [x] Second-parse defense for JSON-encoded proposed changes
- [ ] Sign up via agent flow and verify endpoint paths against live docs
  (paths are inferred — see PROGRESS.md A3)

### Phase F — Task 2 Builds — DONE (code complete; PRs pending)
- [x] SOP-revision training packet generator (`sop_training_packet.py`)
- [x] Agent "report writer" skill as MCP server (`agent_skills/report_writer.py`)
- [ ] Copy builds into `superdocsapp/superdocs-builds` fork and open PRs

### Phase G — Task 3 & Task 4 — PARTIAL
- [x] 10 real-world use cases with buyer companies (`USE_CASES.md`)
- [ ] Demo video (3–5 min) — record after live API verification
- [ ] One-page write-up
- [ ] Architecture diagram (README ASCII version exists; draw proper one)
- [ ] Answer 4 submission questions

### Phase H — Polish & Submit — IN PROGRESS
- [x] README updated (architecture, MCP, endpoints, behavior mapping)
- [x] All new/modified files compile cleanly
- [x] Full test suite: 58/58 pass against docker-compose PostgreSQL
- [x] Migration chain verified; applied to head 20260823_000002
- [x] Live E2E smoke passed (scripts/e2e_smoke.ps1)
- [ ] Final quality pass

## Backend Score
94/100 — itemized breakdown in CHECKLIST.md section "1C-scores".

## Key Constraints
- Do NOT push to git (user will handle)
- Work on a separate branch
- Tests must run without a live API key ✅ (enforced in conftest.py)
- A stranger should be able to clone and run in minutes ✅ (README quickstart)
- No API keys in code or commits ✅ (env-only, never logged)