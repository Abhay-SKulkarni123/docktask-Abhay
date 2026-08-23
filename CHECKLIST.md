# COMPLETE CHECKLIST — Backend Gaps + Frontend Plan

Scope: everything except production deployment and submission mechanics.
Execution order agreed: **(1) test backend → (2) build frontend on the
existing template → (3) integrate frontend ↔ backend.**

---

# PART 1 — BACKEND

## 1A. Done and verified by compile ✅

| Item | File(s) |
|---|---|
| LLM service: OpenAI + deterministic fallback, tenacity retry, cost estimation | `services/llm.py` |
| LLM-backed analysis with fallback | `services/analysis.py`, `agents/analyzer.py` |
| Evidence extraction with character offsets (NULL over fabricated) | `services/evidence_extraction.py` |
| Grounded deliverable generation (LLM + deterministic), idempotent per run | `services/deliverable_service.py` |
| Vector store: pgvector + keyword fallback | `services/vector_store.py` |
| File watcher: watchdog + polling fallback, checksum dedup, incremental refresh | `services/file_watcher.py` |
| MCP server: 14 tools incl. human gate | `mcp_server.py` |
| SuperDocs client: upload/chat/approve/export + second-parse defense | `services/superdocs_client.py` |
| Task 2 Build 1: SOP training packet generator | `services/sop_training_packet.py` |
| Task 2 Build 2: report-writer MCP skill | `agent_skills/report_writer.py` |
| Deliverable model + migration; Document extended (key_entities, claims) | `models/`, `alembic/versions/20260823_000000*` |
| Orchestrator: evidence → vector index → deliverable stages, cost tracking | `services/orchestrator.py` |
| New API endpoints: deliverable GET/POST, conflicts, search, watcher start/stop/status | `api/runs.py`, `api/search.py` |
| Search router registered in main app | `main.py` |
| conftest.py: keyless test fixtures | `tests/conftest.py` |
| Docs: README architecture/MCP/endpoints, PROGRESS.md assumptions, USE_CASES.md, AUDIT.md | root |

## 1B. Backend gaps — MUST FIX (P1) — ALL DONE ✅

- [x] **B1. Run full pytest suite** — 58/58 pass (fixed `check_database_connection` URL normalization bug found by the run).
- [x] **B2. Verify migration chain** — linear, single head; all migrations applied cleanly to `20260823_000001`.
- [x] **B3. Three named proof tests** — already covered by the existing suite:
  - [x] kill-mid-run then resume: `test_run_orchestration_resumes_after_extraction_failure`
  - [x] two concurrent `process_run` calls: `test_concurrent_process_same_run_does_not_duplicate_work`
  - [x] prompt-injection document: `test_prompt_injection_in_document_is_treated_as_data`
- [x] **B4. Byte-proof incremental update** — `tests/test_incremental_update.py`: untouched deliverable sections byte-identical after new arrival; idempotent reprocessing; conflict detection on arrival.
- [x] **B5. Wire conflict detection into watcher arrival path** — `file_watcher.py` calls `detect_conflicts` after each arrival.
- [x] **B6. Findings carry source offsets** — `Finding.evidence_json` (model + migration `20260823_000001` + service + schema) stores evidence_id/document_id/claim/excerpt/offsets per finding.
- [x] **B7. pgvector in docker-compose** — `pgvector/pgvector:pg16` image + `docker/postgres-init/01-extensions.sql`.
- [x] **B-extra. Live E2E smoke test** — `scripts/e2e_smoke.ps1`: full flow over HTTP (health → run → upload → process → deliverable w/ evidence links → conflicts → semantic search → rule → findings w/ offsets → approve gate). PASSED.

## 1C. Backend gaps — SHOULD FIX (P2)

- [ ] **B8. Single-command setup** (`make setup` or `setup.ps1`/`setup.sh`) for behavior 6.
- [ ] **B9. CORS check** — main.py allows localhost:5173 only; confirm it matches the dev port actually used.
- [ ] **B10. Runs list endpoint returns documents/deliverable summary** — frontend needs a run detail payload (documents list, deliverable preview, findings count) to render a review screen without N+1 calls. Add `GET /runs/{id}/detail` composite endpoint.
- [ ] **B11. Watcher status persistence** — `_active_watchers` is in-memory only; document this limitation or persist watcher config so restart can reattach.
- [ ] **B12. Deterministic conflict service upgrade** — at minimum make conflicts reference evidence IDs so the UI can show both sides.

## 1D. Backend — explicitly deferred (documented, not hidden)

- Live SuperDocs API verification (needs account/API key — user action)
- HTTP transport for MCP servers (stdio is sufficient for Claude Code/Cursor)
- Authentication on local API surface
- Semantic SOP diff (line-diff acceptable for controlled SOPs)

---

# PART 2 — FRONTEND (build first, integrate after)

## 2A. Current state (what stays)

The existing template is clean and will be **preserved**: sidebar with brand +
nav sections, topbar with primary button, hero panel with document-stack
visual, workflow panel, health cards grid, activity section, upload dialog,
status dots. All styling lives in `App.css` / `index.css`.

## 2B. Design tokens — SuperDocs official colors

- [ ] **F0. Fetch palette from use.superdocs.app** (inspect computed styles:
  primary/accent colors, background tints, border radius, font stack).
  Record them as CSS custom properties in `index.css`:

```css
:root {
  --sd-primary: <from product>;
  --sd-primary-hover: <from product>;
  --sd-accent: <from product>;
  --sd-bg: <from product>;
  --sd-surface: <from product>;
  --sd-border: <from product>;
  --sd-text: <from product>;
  --sd-text-muted: <from product>;
  --sd-success / --sd-warning / --sd-danger: <from product>;
}
```

Then re-point App.css color literals to these variables. Template structure
unchanged; only colors/typography align with the official product.

## 2C. New screens/components (all reuse existing classes where possible)

Navigation currently has Overview / Documents / Runs / Settings buttons that
do nothing. Plan wires them to real views while keeping the same shell.

- [ ] **F1. Router/state wiring** — lightweight view switching via React state
  (no react-router dependency needed): `overview | documents | runs | settings`.
  Sidebar nav items become active per view (class already exists).

- [ ] **F2. Documents view**
  - List of uploaded documents across runs (grid of cards using health-card style)
  - Drag-and-drop zone reusing `.upload-dropzone`
  - Multi-file upload → creates ONE run with many documents (backend supports it)

- [ ] **F3. Runs view**
  - Table/list of all runs: id, status dot, stage, review status, cost, duration
    (data from `GET /runs`)
  - Click a run → Run Detail view

- [ ] **F4. Run Detail view** (the core review interface — behavior 3 made visible)
  - Stage stepper: INGEST → EXTRACT → ANALYZE → REVIEW → COMPLETE using status dots
  - Documents tab: per-document summary, word counts, key entities chips
  - Evidence tab: claim + excerpt + offset location (jump-to-context display)
  - Conflicts tab: two-sided contradiction cards from `GET /runs/{id}/conflicts`
  - Findings tab: item-by-item approve/reject per finding (per-item resolve API),
    plus run-level Approve/Reject gate
  - Deliverable tab: rendered markdown of the grounded report with evidence
    links shown as citations `[1]` linking to the Evidence tab
  - Cost panel: stage timings bar + tokens + estimated cost (behavior 10 visible)

- [ ] **F5. Rules view (inside Run Detail or Settings)**
  - Create rule form (name, requirement, severity)
  - List rules with evaluate button → findings appear

- [ ] **F6. Search box** (in Run Detail) — semantic search over the run's
  documents, results as excerpt cards with similarity score

- [ ] **F7. Watcher control** (Run Detail) — pick a folder path, start/stop
  watching, show live status; new arrivals appear in documents list

- [ ] **F8. Overview page upgrades** (keep hero, replace placeholders)
  - Recent activity now lists real runs (last 5) instead of empty state
  - Health cards gain an "LLM mode" card: OpenAI connected vs deterministic
    fallback (honest display)

- [ ] **F9. Polling/live updates** — poll run status every 2–3s while a run is
  processing so stage changes appear without manual refresh

- [ ] **F10. Error/loading polish** — every fetch gets loading skeleton or
  spinner consistent with template; errors surface in template's error styles

## 2D. Frontend file structure (keeps single-template approach)

```text
frontend/src/
├── api.js            # extend: runs, documents, deliverable, findings, rules, search, watcher
├── theme.css         # NEW: SuperDocs design tokens (F0)
├── components/
│   ├── Sidebar.jsx        # extracted from App.jsx (same markup)
│   ├── Header.jsx
│   ├── StatusDot.jsx
│   ├── StageStepper.jsx   # F4
│   ├── EvidenceCard.jsx   # F4
│   ├── ConflictCard.jsx   # F4
│   ├── FindingRow.jsx     # F4/F5
│   └── CostPanel.jsx      # F4
├── views/
│   ├── Overview.jsx       # current home content
│   ├── Documents.jsx      # F2
│   ├── Runs.jsx           # F3
│   ├── RunDetail.jsx      # F4–F7
│   └── Settings.jsx       # placeholder → API base URL + LLM mode display
├── App.jsx           # shell + view switching (template preserved)
├── App.css           # unchanged structure; colors → CSS vars
└── index.css         # tokens imported here
```

## 2E. Frontend acceptance criteria

- [ ] Template visually identical to today except colors match SuperDocs product
- [ ] All four nav items functional; no dead buttons
- [ ] Full flow clickable end-to-end: upload → process → watch stages → review
      findings item-by-item → approve → see grounded deliverable with citations
- [ ] No console errors; graceful error states on every API failure
- [ ] Responsive down to ~900px (sidebar collapses like current mobile-brand)

---

# PART 3 — EXECUTION ORDER (agreed)

## Step 1 — Test backend first
1. Start docker-compose PostgreSQL → run `pytest` → fix failures (B1)
2. Verify alembic chain (B2); apply migrations cleanly
3. Write + pass the three proof tests (B3), byte-proof test (B4)
4. Wire conflicts into watcher (B5), findings offsets (B6), pgvector compose (B7)

## Step 2 — Build frontend (on existing template)
5. F0 tokens from superdocs.app → theme.css
6. Extract components, add views F1→F8 (static-first with mocked data OK)
7. F9 polling + F10 polish

## Step 3 — Integrate
8. Point views at real endpoints; add B10 composite endpoint if needed
9. End-to-end manual pass: upload → process → review → approve → deliverable
10. Re-run backend tests; run frontend build (`npm run build`) clean

## Step 4 — Then (out of scope here)
Production polish, demo video, write-up, submission.