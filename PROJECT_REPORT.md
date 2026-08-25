# SuperDocs — Project Report

Single source of truth for **what the assignment asked**, **what this repository
delivers**, the **integration gaps** (honest, unvarnished), and **how to run /
demo** the system. Written against `SuperDocs-Task-Engineer.pdf`.

## 1. What the assignment asked

An **agentic document-intelligence review system** plus four delivery tracks:

**Task 1 — Agentic System** — an orchestrator over a pile of documents that moves
through visible stages and can be inspected / operated by a human. Judged by five
*floor behaviors* and five *differentiators*, realized across three *movements*:

| | Requirement |
|---|---|
| **Floor behaviors** | B1 visible stages; path changes on decisions. B2 survives stop mid-run. B3 human gate (approve/reject/resolve). B4 fully machine-drivable. B5 never bluffs (evidence offsets NULL when excerpt not found). |
| **Differentiators** | D6 stranger can run it (one-command setup). D7 works without an LLM key. D8 prompt-injection resistant. D9 concurrent-run safe. D10 reports its cost. |
| **Movements** | A) understand the pile. B) examine vs rules → findings. C) stay alive (watcher + incremental + byte-proof). |

**Task 2 — Builds:** Build 1 = SOP revision training packet (delta diff, role
handouts, quiz, attestation, export). Build 2 = report-writer MCP agent skill
(report structuring → upload/chat/approve/export).
**Task 3 — Use cases:** 10 cases with named buyers.
**Task 4 — Show it:** video, one-pager, architecture diagram, four questions.

## 2. What is built — status vs. the PDF

### 2.1 Floor behaviors — all held; each has a regression test
| PDF | Status | Evidence |
|---|---|---|
| B1 visible stages | ✅ | `Run.current_stage` persisted; INGEST→EXTRACT→ANALYZE→REVIEW→COMPLETE; retry/skip/fail escalation. |
| B2 stop/resume | ✅ | Per-doc checkpoints; `test_kill_and_resume_run`. |
| B3 human gate | ✅ | `approve_run`/`reject_run`/`resolve_finding` (+ MCP tools). |
| B4 machine-drivable | ✅ | MCP server (14 tools); full flow incl. approval in one chain. |
| B5 never bluffs | ✅ | Evidence offsets NULL when excerpt not found; guarded transitions. |

### 2.2 Differentiators
| PDF | Status |
|---|---|
| D6 one-command setup | ✅ `setup.ps1` / `setup.sh` |
| D7 no-LLM-key needed | ✅ 59/59 tests pass w/ `OPENAI_API_KEY=""`; hash-embeddings fallback |
| D8 injection-resistant | ✅ `test_prompt_injection_in_document_is_treated_as_data` |
| D9 concurrent-safe | ✅ `test_concurrent_process_same_run_does_not_duplicate_work` |
| D10 cost tracking | 🟡 timing always; tokens/$ only with live key |

### 2.3 Movements
| PDF | Status |
|---|---|
| A — understand the pile (txt/pdf/docx/md/html/csv/json) | ✅ |
| B — examine vs rules → findings w/ offsets + evidence refs | ✅ |
| C — watcher, checksum dedup, byte-proof incremental | ✅ `test_incremental_update.py` |

## 2.4 Task 2 builds
| Build | Status |
|---|---|
| Build 1 — SOP training packet (delta diff, role handouts, quiz, attestation, SuperDocs export) | ✅ code-complete |
| Build 2 — report-writer MCP agent skill | ✅ code-complete (verified live in E2E) |

## 2.5 Task 3 & 4
| Item | Status |
|---|---|
| Task 3 — 10 use cases, named buyers | ✅ `USE_CASES.md` |
| Task 4 — video / one-pager | ❌ not produced |
| Task 4 — architecture diagram (ASCII) | ✅ in README |
| Task 4 — "four questions" | 🟡 in `EVALUATION.md` |

## 2.6 Frontend (rebuilt on your existing template)
Built on the template, preserving the sidebar/header markup and all component
contracts. Functionality is prioritized — every view calls a real endpoint that
returned 200 in the live E2E run:

- `App.jsx` — shell, topbar, workspace; **the mojibake in the screenshot
  (`â€` Overview`, `âŒ‚`, …) is fixed**: icons are now `⌂ ▤ ◷ ⚙ …`, no BOM.
- `views/Overview` · `Documents` · `Runs` · `RunDetail` (8 tabs: Documents,
  Evidence, Conflicts, Findings, Rules, Deliverable, Search, Watcher) +
  `components/StatusDot` / `StageStepper` / `api.js`.
- Colors switched to **SuperDocs blue** (`--accent #2563eb`, `--accent-dark
  #1d4ed8`, dark `--ink #0f172a`, neutral surfaces); green kept only for
  *semantic success* status. Build: 24 modules, 0 errors.

## 3. Integration: API & database — what works and the gaps

### 3.1 Local SuperDocs-style API — INTEGRATED & VERIFIED ✅
This is a FastAPI service (`backend/app/main.py`, :8000) that *implements* the
agentic flow. It is **not** a thin client over the public product.

| Layer | Surface | Status |
|---|---|---|
| Database | PostgreSQL 16 + pgvector (docker-compose, :5433) | ✅ `/health` → `"database":"connected"` |
| Migrations | Alembic | ✅ `upgrade head` clean |
| ORM | `Run, Document, Evidence, Finding, Conflict, Deliverable` | ✅ |
| REST API | 19 OpenAPI paths | ✅ verified via `/openapi.json` |
| Vector search | pgvector; OpenAI embeddings or hash-based fallback | ✅ E2E search returned 1 hit |
| LLM | Optional (OpenAI if key, else deterministic fallback) | ✅ |
| MCP | 14 tools (`mcp_server.py`) | ✅ |
| CORS | `localhost:5173` / `127.0.0.1:5173` | ✅ |

> **Bug found & fixed in this pass:** `GET /runs/{id}/detail` returned **HTTP
> 500**. Cause: `DocumentSummary` / `DeliverableSummary` (Pydantic v2) lacked
> `model_config = ConfigDict(from_attributes=True)`, so
> `model_validate(orm_object)` raised `ValidationError`. Fixed; covered by a new
> regression test `test_run_detail_composite_does_not_500`. Suite: **59 passed**.

### 3.2 SuperDocs public API (`api.superdocs.app`) — wired, not yet live-verified 🟡 (A3)
A full client exists: `backend/app/services/superdocs_client.py` implements the
four-call contract — upload `POST /v1/documents`, chat `POST /v1/chat`, approve
`POST /v1/approve`, export `POST /v1/export` — with `Bearer` auth, and
`get_superdocs_client()` returns `None` when no key is set so callers degrade to
local processing.

Consumed by:
- Build 1 — `services/sop_training_packet.py` (training-packet export step)
- Build 2 — `agent_skills/report_writer.py` (report export step)

The core analysis pipeline (ingest → extract → analyze → review) is local and
does not depend on it. These endpoints are **inferred, not verified live** — a
real key is needed to confirm them. Set `SUPERDOCS_API_KEY` in `.env` to
activate the export path; leave it empty for fully-offline operation.

### 3.3 Database-specific limitations 🟡
- The **file-watcher registry is in-memory** (`_active_watchers` in `runs.py`).
  Works within a server session (covered by `test_watcher_*`), but will not
  survive a server restart — documented, not masked.
- `OPENAI_API_KEY` is empty by default → deterministic fallback. Cost/token
  counters therefore read `0` until a live key is provided (D10 is half-live by
  design).

## 4. How to run it
```powershell
git clone <repo>
cd SuperDocs
.\setup.ps1          # Windows  (bash setup.sh on macOS/Linux)
docker compose up -d
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000 --host 0.0.0.0   # backend
# separate terminal:
cd frontend
npm run dev          # -> http://localhost:5173
npm run build        # production -> dist/
```
`.env` (current):
```
DATABASE_URL=postgresql://superdocs:superdocs_dev@localhost:5433/superdocs
OPENAI_API_KEY=        # empty -> deterministic fallback (set to enable real LLM)
SUPERDOCS_API_KEY=     # optional; activates live SuperDocs export (A3)
```
Tests: `.venv\Scripts\python -m pytest -q` → **59 passed**.

## 5. How to use / demo (E2E walk-through)
`powershell -File scripts\e2e_smoke.ps1` replays all of this over HTTP:
1. Open `http://localhost:5173`. Sidebar: Overview / Documents / Runs / Settings;
   topbar **Upload document**.
2. **Documents** → drag / drop files → creates **one run** holding all docs →
   success screen links to the run.
3. Open the run in **RunDetail**. The **stage stepper** advances
   INGEST → EXTRACT → ANALYZE → REVIEW → COMPLETE (polls live). **Process**
   runs the pipeline and the run **pauses at REVIEW** for human input.
4. 8 tabs: Documents · Evidence (offsets, NULL when not found) · Conflicts ·
   Findings (resolve per item) · Rules (create → evaluate) · Deliverable
   (grounded, links evidence) · Search (semantic, pgvector) · Watcher.
5. **Cost panel** — per-stage timing bars + total time + model name (tokens/$
   appear once a live `OPENAI_API_KEY` is set).
6. **Approve** → `status=completed stage=complete review=approved`.

Verified live output: `documents=1 findings=0 conflicts=0` then
`status=completed stage=complete review=approved` →
`=== E2E SMOKE TEST PASSED ===`.

## 6. Submission-readiness
| Area | Status this pass |
|---|---|
| Backend tests | ✅ 59/59 |
| Backend E2E smoke | ✅ PASSED over live HTTP |
| Frontend build | ✅ 24 modules, 0 errors |
| `/runs/{id}/detail` 500 | ✅ fixed + regression test |
| Screenshot mojibake | ✅ fixed |
| SuperDocs-blue palette | ✅ applied (F0: hexes inferred, not scraped) |
| Repo rename `doctask-<name>` + invite `o-kadam` | ❌ GitHub-UI task |
| Task 4 video / one-pager / drawn diagram | ❌ not produced |
| Live `superdocs.app` integration | 🟡 needs your API key (A3) |

Assumptions (logged in `PROGRESS.md`): **A1/A2** — no-key deterministic fallback
is a real implementation, not a mock. **A3** — SuperDocs public-API endpoints
inferred, not verified live. **F0** — color tokens approximated from the
marketing site, not scraped from `use.superdocs.app` live CSS.

## 7. Remaining (manual / verification)

1. `docker compose up -d && alembic upgrade head && uvicorn …` then
   `cd frontend && npm run dev` — walk upload → process → approve → deliverable.
2. Set `OPENAI_API_KEY` to see real LLM extraction + cost counters.
3. Live-verify the SuperDocs export path (`superdocs_client.py`) with your key —
   it is already wired into the Build 1 / Build 2 export steps.
4. Rename the GitHub repo to `doctask-<your-name>` and invite `o-kadam`.
5. Produce Task 4 video / one-pager / final diagram.




