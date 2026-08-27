# Demo Recording Script — 3 to 5 Minutes

This is a script for you to record. Do not record until you read through it and adjust to match your actual setup.

## Pre-Record Checklist

- [ ] Docker PostgreSQL running (`docker compose ps`)
- [ ] Backend running (`uvicorn backend.app.main:app --reload`)
- [ ] Frontend running (`cd frontend && npm run dev`)
- [ ] Browser open to `http://localhost:5173`
- [ ] Swagger open in second tab: `http://localhost:8000/docs`
- [ ] Terminal visible for test run at the end

---

## [0:00 - 0:20] OPENING

**Say:** "This is an agentic document intelligence system. It takes in related documents, extracts facts with evidence tracing, checks them against rules, and produces grounded deliverables. A human gates every commit. A machine can drive the whole flow."

**Show:** The README.md on screen, one sentence description.

---

## [0:20 - 1:00] DOCUMENT INGESTION (Movement A)

**Do in the UI:**

1. Open `http://localhost:5173`
2. Click **Upload document** in the topbar
3. Upload 2-3 synthetic documents (use files from `backend/tests/` or create simple .txt files with contradicting claims — e.g., two contracts with different payment terms)
4. Show the documents appearing in the Documents view

**Say:** "I'm uploading related documents — two contracts with different payment terms. The system will find the disagreement."

---

## [1:00 - 1:45] PROCESSING (Movements A + B)

**Do in the UI or Swagger:**

1. Open the run in RunDetail
2. Click **Process** (or `POST /runs/{id}/process` in Swagger)
3. Watch the stage stepper advance: INGEST → EXTRACT → ANALYZE → REVIEW
4. Show the deliverable tab — evidence links with character offsets

**Say:** "The pipeline moves through visible stages. Each document is checkpointed after extraction and analysis. The deliverable links every claim to evidence with character offsets into the source."

**If using Swagger:** Show `POST /runs/{id}/process` returning 200, then `GET /runs/{id}` showing `current_stage: "review"`.

---

## [1:45 - 2:15] RULES AND FINDINGS (Movement B)

**Do in Swagger:**

1. `POST /rules` — create a compliance rule:
   ```json
   {
     "name": "Payment terms must be net 30 or less",
     "requirement": "Payment terms must be net 30 or less"
   }
   ```
2. `POST /rules/evaluate` — evaluate against documents
3. Show findings generated with evidence references
4. `POST /findings/{id}/resolve` — resolve one finding
5. Show that other findings remain (item-by-item gate)

**Say:** "The user defines rules. The system checks documents against them and produces findings, each linked to evidence. Resolving one finding does not discard the rest."

---

## [2:15 - 2:45] HUMAN GATE + COST (B3 + D10)

**Do in Swagger:**

1. `POST /runs/{id}/approve` — approve the run
2. Show `GET /runs/{id}` — `status: "completed"`, `review_status: "approved"`
3. Show `stage_timings_json` in the response — per-stage duration in milliseconds

**Say:** "The run pauses at REVIEW until a human approves or rejects. Stage timings are always recorded — extract, analyze, deliverable each show how long they took."

**Note:** Token counts and estimated cost require a live `OPENAI_API_KEY`. Do not claim they are visible without the key.

---

## [2:45 - 3:15] FILE WATCHER (Movement C)

**Do in Swagger:**

1. `POST /runs/{id}/watch` — start watching a directory:
   ```json
   { "watch_dir": "/tmp/test-watch" }
   ```
2. In a terminal, copy a new file into `/tmp/test-watch/`
3. Show the file being detected and processed
4. Show the deliverable updated (not rewritten — point out existing sections are unchanged)

**Say:** "When new documents arrive, the system produces a focused update. Checksum deduplication prevents double-processing. Untouched sections stay byte-identical — proven by an automated test."

---

## [3:15 - 3:45] TASK 2 BUILDS

**Show in Swagger:**

1. `POST /training-packet` — SOP training packet:
   ```json
   {
     "old_text": "Original SOP content...",
     "new_text": "Revised SOP content...",
     "role": "operator"
   }
   ```
   Show: delta-only handout, quiz questions, attestation with revision number

2. `POST /report` — Report writer:
   ```json
   {
     "research_text": "Messy multi-paragraph research answer..."
   }
   ```
   Show: structured report with headings, summary, findings

**Say:** "Two additional builds. The SOP training packet diffs controlled revisions and generates role-specific handouts. The report writer skill turns any agent's research into a structured, exportable report."

---

## [3:45 - 4:15] TESTS

**Do in terminal:**

```bash
cd backend
python -m pytest -q
```

Show: **155 passed**

**Say:** "155 tests pass without live API keys. The suite covers kill-and-resume, concurrent runs, prompt injection, byte-proof incremental updates, no-findings honest output, and both Task 2 builds."

---

## [4:15 - 4:30] CLOSING

**Say:** "The system works with or without an LLM key. Deterministic fallbacks produce real output on a fresh clone. Every claim traces to evidence. A human gates every commit. A machine can drive the whole flow over MCP."

**Stop recording.**

---

## Things That Require a Live API Key (Do Not Demo Without Key)

- Real LLM extraction (currently deterministic fallback)
- Token counts and estimated cost in cost panel
- SuperDocs export (PDF upload/approve/export chain)

## Things That Are Fully Working Without a Key

- Document upload and text extraction
- Deterministic analysis (summaries, claims, entities)
- Evidence extraction with character offsets
- Rule evaluation and finding generation
- Conflict detection
- Grounded deliverable generation
- File watcher incremental updates
- Human gate (approve/reject)
- MCP server (14 tools)
- SOP training packet (delta diff, handouts, quiz)
- Report writer (structuring, template rendering)
- All 155 tests
