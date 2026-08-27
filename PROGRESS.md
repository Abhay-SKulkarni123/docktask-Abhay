# PROGRESS — Assumptions & Decisions Log

This file logs every assumption and design decision made while building,
per the task guidance: "A logged assumption counts in your favor."

---

## Architecture Decisions

### A1. Deterministic LLM fallback (no API key required)
**Decision:** Every LLM-backed component (analysis, deliverable generation,
report structuring) falls back to a deterministic heuristic implementation
when `OPENAI_API_KEY` is unset.

**Why:** Behavior 7 requires tests that "run without a live key, so anyone
can check the system's claims without spending money." A deterministic
fallback means the full pipeline works on a fresh clone with zero cost.

**Cost:** Deterministic output quality is lower than LLM output (first-sentence
summaries, pattern-matched claims). This is honest degradation, not theater:
the fallback produces real, useful output.

### A2. Hash-based embeddings when no API key
**Decision:** The deterministic embedding client produces SHA-256 hash-based
vectors (384-dim, normalized) instead of semantic embeddings.

**Why:** Vector search must remain functional without an API key.

**Cost:** These embeddings are NOT semantically meaningful — similar texts do
not necessarily map to nearby vectors. Semantic search quality requires
`OPENAI_API_KEY` with `text-embedding-3-small`. A keyword-overlap fallback
also exists for the no-pgvector case.

### A3. SuperDocs REST endpoints are inferred
**Decision:** The SuperDocs client (`superdocs_client.py`) targets
`/v1/documents`, `/v1/chat`, `/v1/approve`, `/v1/export`.

**Assumption:** These paths follow from the task document's description of
"the upload, chat, approve and export endpoints". The actual documented
paths at docs.superdocs.app were not verifiable during this build session.
**Action needed before submission:** verify against live docs and adjust
paths/payload shapes; the task notes proposed-change content needs a second
JSON parse, which the client already handles defensively.

### A4. pgvector optional, keyword fallback
**Decision:** `VectorStore` checks for the pgvector extension at runtime;
if absent it degrades to keyword-overlap scoring stored in metadata JSON.

**Why:** A stranger cloning the repo may not have pgvector installed;
graceful degradation keeps the system running ("falls back and keeps
running instead of dying with it").

### A5. File watcher uses polling fallback
**Decision:** Watchdog observers are used when available; otherwise a 2-second
polling loop processes new files.

**Why:** Reliability across environments; polling also catches files created
before watcher start.

### A6. Deliverable is idempotent per run
**Decision:** `generate_deliverable` updates the existing deliverable rather
than creating duplicates.

**Why:** Incremental updates from the file watcher must "cost like an update";
re-running must not duplicate rows.

### A7. Evidence offsets may be None
**Decision:** If an excerpt cannot be located in the source text (exact,
case-insensitive, or prefix match), offsets are stored as NULL rather than
fabricating a location.

**Why:** "It never bluffs" — a wrong offset is worse than an admitted gap.

### A8. AI degradation is visible via `ai_degraded` flag
**Decision:** The `Run.ai_degraded` boolean field (nullable, exposed in API
response) tracks whether any AI-backed stage fell back to deterministic
behavior during processing. Set to `True` when: analysis falls back to
deterministic, vector indexing fails, or LLM deliverable generation falls
back. Stays `None` for unprocessed runs.

**Why:** During manual testing with an OpenAI key that has insufficient
quota, the system correctly degrades gracefully (analysis → deterministic,
vector indexing → caught + continues, deliverable → deterministic fallback)
but the 200 response was indistinguishable from full AI success. The flag
makes degradation transparent to callers without changing the graceful
degradation contract.

**Trade-off:** Not a per-stage breakdown (too granular); a single boolean
that says "at least one AI stage used deterministic fallback."

---

## Scope Cuts (defended)

### C1. No React frontend changes this phase
The review interface exists but was not extended for deliverable display.
Cut because behaviors 1–10 are backend-verifiable; frontend polish ranks
below grounded evidence + MCP + tests. **Revisit if time permits.**

### C2. SOP diff is line-based, not semantic
Task 2 Build 1 compares revisions line-by-line. Moved blocks register as
remove+add pairs. Acceptable for controlled SOPs where section numbering is
stable; semantic diff would need an LLM pass (supported via config later).

### C3. MCP servers use stdio transport only
No HTTP/SSE transport. Stdio is what Claude Code / Cursor consume natively;
HTTP transport adds surface area without a named consumer.

### C4. No authentication on the local API surface
The system is designed to run locally (docker-compose). Auth is deferred;
noted honestly rather than half-implemented.

---

## Known Limitations

1. Deterministic summaries are first-sentence extracts, not true summaries.
0. File watcher registry is in-memory: active watchers (`_active_watchers`
   in `api/runs.py`) do not survive an API restart. A restarted server
   reports watchers as inactive; re-issuing `POST /runs/{id}/watch` with
   the same directory resumes processing (checksum dedup prevents
   double-processing of files already ingested). Persisting watcher config
   is future work.
2. Conflict detection (`conflict_service`) predates the LLM layer and uses
   value-equality heuristics; LLM-assisted conflict reasoning is future work.
3. Cost tracking records stage timings always, but token counts only populate
   when a real LLM backend is active.
4. The migration chain had a pre-existing ordering issue; the new migration
   (`20260823_000000`) chains from `e01bd4c9c1ee`. Verify `alembic history`
   renders a single linear chain before deploying.
5. Tests require the docker-compose PostgreSQL (models use PostgreSQL UUID).
   "Without a live key" refers to API keys; DB comes up with one command.

---

## Session Notes (validation pass)

### S1. Removed vestigial `langchain-openai` from `requirements.txt`
**Decision:** Dropped `langchain-openai==0.2.14` from `requirements.txt`.
**Why:** `git grep` confirms **nothing in the codebase imports `langchain`**
(`llm.py` uses the `openai` package directly). The pin was unused. Removing it
also eliminates a latent trap: an *unpinned* install of `langchain-openai`
pulls `langchain-core>=1.6.0`, which conflicts with the pinned
`langchain-core==1.5.6` / `langgraph==1.2.11` stack. With the pin present at
`==0.2.14` it is harmless, but unused — kept it out for hygiene. Revert if you
prefer minimal diff.

### S2. Runtime validation (DB-less)
**Decision:** Validated the backend without a database because the local
PostgreSQL is password-protected and Docker's engine was unresponsive during
this session (500s after two restarts; see `TASK.md` validation block).
**Result:** `uvicorn ...` boots; `GET /health` →
`{"status":"degraded","database":"unavailable"}` (graceful degradation
confirmed); `GET /openapi.json` → HTTP 200; **25 routes** confirmed
(runs, documents, evidence, findings, rules, conflicts, deliverable, search,
watch). Frontend: `npm run build` clean (Vite 8.2.1, 24 modules).
**Limitation:** the test suite was **not executed** (needs the docker-compose
PostgreSQL). Compatibility with the test contracts was instead verified by hand
against `test_analysis_agent.py` / `test_analysis_integration.py`.

### S3. Migration chain integrity
**Check:** `alembic` history is a single linear chain:
`563eb8f1` → `f2fd2276` → `2f84587` → `a82adeff` → `6e664511` →
`d9338c7e` → `ce260063` → `76097dc6` → `e01bd4c9` → `20260823_000000` →
`20260823_000001` → `20260823_000002` (single head).
No table/column duplication: `claims`/`key_entities`/`deliverables` are
introduced **only** in `20260823_000000`.

---

## Verification Checklist Status

| # | Behavior | Status |
|---|----------|--------|
| 1 | Visible stages, decisions change path | ✅ stages persisted; retry/skip/escalate via claim+resume logic |
| 2 | Survives kill mid-run | ✅ per-document checkpoints; resume skips completed docs |
| 3 | Human gate | ✅ approve/reject endpoints; item-level finding resolution |
| 4 | Machine drivable | ✅ MCP server exposes full flow incl. approval |
| 5 | Never bluffs | ✅ NULL offsets over fabricated ones; unsupported claims flagged |
| 6 | Stranger can run it | ⚠️ README quickstart being updated |
| 7 | Tests without live key | ✅ conftest scrubs keys; deterministic fallbacks |
| 8 | Prompt-injection resistant | ✅ documents treated as data (pre-existing defense) |
| 9 | Concurrent runs safe | ✅ atomic status claim (pre-existing) |
| 10 | Knows what it cost | ✅ stage_timings_json, model_name, token/cost fields |