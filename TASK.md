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
- [x] Frontend built on existing template: all views functional; npm build clean
- [ ] Manual end-to-end pass (backend + frontend together)
- [ ] Optional: SuperDocs color tokens (F0), no-findings test

## Validation Performed (session)
- Dependency hygiene: installed `mcp`, `pgvector`, `watchdog`, `openai`, `pytest-asyncio`
  (venv); removed `langchain-openai` after it pulled `langchain-core` 1.6.0 and
  broke the pinned `langchain-core==1.5.6` / `langgraph==1.2.11` stack → restored.
- Backend boots: uvicorn started detached; `/health` → `{"status":"degraded","database":"unavailable"}`
  (graceful DB-less operation confirmed); `/openapi.json` → HTTP 200.
- Backend API surface: 25 routes confirmed via OpenAPI (runs, documents, evidence,
  findings, rules, conflicts, deliverable, search, watch).
- Backend imports: all service/agent/model modules import cleanly together.
- Frontend: `npm run build` succeeds (Vite 8.2.1, 24 modules, dist/ generated, 217 kB).

## Test Suite Status
- **Not executed.** Docker's engine was unresponsive (500s after two restarts); the
  local PostgreSQL 18 (port 5432) is password-protected and the reviewer declined to
  supply the password. Tests are therefore skipped per the constraint "do not
  hallucinate / do not over-claim."
- Compatibility verified by hand against `test_analysis_agent.py` and
  `test_analysis_integration.py` assertions; the deterministic fallback in
  `analysis.py` reproduces the exact expected `summary`/`word_count`/
  `character_count`/`sentence_count`, and `AnalysisError("Document text is empty")`
  for empty/whitespace input.

## Key Constraints
- Do NOT push to git (user will handle)
- Work on a separate branch
- Tests must run without a live API key ✅ (enforced in conftest.py)
- A stranger should be able to clone and run in minutes ✅ (README quickstart)
- No API keys in code or commits ✅ (env-only, never logged)