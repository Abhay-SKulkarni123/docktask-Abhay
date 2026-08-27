# SuperDocs — A Complete Getting-Started Guide

This guide exists because the previous getting-started material assumed context
a first-time contributor does not have. It is written end to end for a newcomer
who has just cloned the repo and wants a runnable system. Every command here
was verified against the local environment.

> Companion record: the genuine friction that motivated this guide is logged in
> [`FRICTION_LOG.md`](FRICTION_LOG.md). Read them together — the log explains
> *why* each step is the way it is.

---

## 1. What SuperDocs is (90 seconds)

SuperDocs is an **agentic document-intelligence platform**. You give it a pile
of *related* documents that describe one reality (contracts + amendments, loan
files, SOP revisions). It:

1. Uploads and extracts text.
2. Analyzes every document (with an LLM when configured, deterministically
   otherwise).
3. Produces evidence-grounded claims and a deliverable where every statement
   traces to the source.
4. Pauses for a **human gate** — nothing lands unapproved.
5. Can be driven by a **machine** over [MCP](#5-mcp-machine-interface), or by
   a human through the React app.

The "build **ON** SuperDocs" rule, from the open task list, means any addition
uses these four SuperDocs capabilities — never a reimplementation.

## 2. The four-call contract

Every SuperDocs integration rests on four calls:

| Step | Method | Purpose |
|---|---|---|
| `upload_document` | POST `/v1/documents` | Put a file in |
| `send_edit` | POST `/v1/chat` | Ask for a change |
| `approve_changes` | POST `/v1/approve` | Human-gate the change |
| `export_document` | POST `/v1/export` | Get the finished file |

Our client (`backend/app/services/superdocs_client.py`) implements exactly this
contract. The SOP packet and the two MCP skills build on it.

## 3. The band legend (so you can read the open task list)

From the open task list's own page 1:

- **S1 — starter:** one clear surface path, no external integration, no
  long-lived state. Finish the core early, spend the rest on polish.
- **S2 — solid (default):** two to four surfaces, or one surface against a
  real data shape.
- **S3 — stretch:** five or more surfaces, a long-running loop, an external
  integration, or a fidelity round-trip.

The band describes the *build*, not you. A clean S1 beats a half-finished S3.

## 4. Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- Docker Desktop (for PostgreSQL + pgvector)
- Git

> **PostgreSQL note:** vector search needs the `pgvector` extension. Use the
> image `pgvector/pgvector:pg16` (already set in `docker-compose.yml`). A stock
> `postgres:16` image will fail with "type vector does not exist". See the
> friction log, entry 3.

## 5. Environment

1. Copy the example:

   ```bash
   cp .env.example .env
   ```

2. Set the LLM key you have. Precedence, in order:
   1. A GitHub Copilot token (reused from `opencode`'s `auth.json`) — free.
   2. `LLM_API_KEY` (+ optional `LLM_BASE_URL`) for any OpenAI-compatible
      endpoint.
   3. `OPENAI_API_KEY` for OpenAI.

3. No key? **That is fine.** The app runs on honest deterministic fallbacks —
   no LLM, no embeddings API — and tests force this mode. You just get
   heuristic (but real) summaries and hash embeddings.

> **Beware:** `config.py` reads `.env` from the repo root. `.env` is git-ignored
> and must never be committed.

## 6. Install and run

```bash
# 1. Backend deps
python -m venv .venv
source .venv/Scripts/activate        # Windows (Git Bash)
pip install -r requirements.txt

# 2. Database
docker compose up -d
docker exec superdocs-postgres pg_isready -U superdocs -d superdocs   # -> "accepting connections"

# 3. Run any pending migrations
alembic upgrade head

# 4. Backend
uvicorn backend.app.main:app --reload
# -> http://127.0.0.1:8000/docs  (Swagger)

# 5. Frontend (in a second terminal)
cd frontend
npm install
npm run dev
# -> http://localhost:5173
```

Health check: `curl http://127.0.0.1:8000/health` should return
`{"status":"ok","database":"connected"}`.

> **Two frontends:** `frontend/` is the working React app. `superdocs-portfolio/`
> is the separate Next.js **case-study portfolio** that presents the build. If
> you only want the product, use `frontend/` (friction log, entry 5).

## 7. Run a quick analysis (no UI)

The fastest end-to-end check: create a run, — actually the fastest is the MCP
smoke test in §8. To drive the full pipeline over the API:

```bash
curl -X POST http://127.0.0.1:8000/runs
# note the run_id from the response, then:
curl -X POST http://127.0.0.1:8000/runs/<run_id>/process
curl -X POST http://127.0.0.1:8000/runs/<run_id>/approve
curl http://127.0.0.1:8000/runs/<run_id>/deliverable
```

Each step is visible in the run's `current_stage`:
`INGEST → EXTRACT → ANALYZE → REVIEW → COMPLETE`.

## 8. MCP: the machine interface (and how to debug it)

Two MCP servers ship:

- `python -m backend.app.mcp_server` — the full lifecycle (`create_run`,
  `upload_document`, `process_run`, `approve_run`, `reject_run`,
  `generate_deliverable`, ...).
- `python -m backend.app.agent_skills.report_writer` — `write_report` skill.
- `python -m backend.app.agent_skills.doc_maintainer` — the document-maintenance
  skill (writes `maintain_document` / `report_maintenance`).

Configure one in Claude Code / Cursor / opencode:

```json
{
  "mcpServers": {
    "superdocs": {
      "command": "python",
      "args": ["-m", "backend.app.mcp_server"]
    }
  }
}
```

**When MCP "does nothing":** stdio MCP is silent until a client speaks the
protocol, and an import error is written to the *client's* log, not your
terminal (friction log, entry 2). Verify the server in isolation:

```bash
python - <<'PY'
import asyncio, json, subprocess, sys
proc = subprocess.Popen([sys.executable, "-m", "backend.app.mcp_server"],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
msg = {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
  "protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"smoke","version":"1"}}}
out, _ = proc.communicate(json.dumps(msg)+"\n")
print(out[:400])
PY
```

If that prints no `result`, the server itself is failing before the protocol —
fix that first.

## 9. Testing

PostgreSQL must be up. From the repo root:

```bash
pytest -q
```

Tests always scrub `OPENAI_API_KEY` / `SUPERDOCS_API_KEY` (via `conftest.py`)
so they run fully on deterministic fallbacks and never spend money.

Frontend lint/build:

```bash
cd frontend && npm run lint && npm run build
```

## 10. Where the built-on-SuperDocs pieces live

| Asset | Path |
|---|---|
| SOP-revision training packets | `backend/app/services/sop_training_packet.py` |
| Agent report-writer MCP skill | `backend/app/agent_skills/report_writer.py` |
| Doc-maintainer MCP skill | `backend/app/agent_skills/doc_maintainer.py` |
| Bounded-run honest report | `backend/app/services/bounded_run.py` |
| Legal template pack | `backend/app/template_packs/legal/` |

## 11. Common errors, decoded

- **`type vector does not exist`** → wrong Postgres image; use
  `pgvector/pgvector:pg16` (friction log, entry 3).
- **Silent deterministic fallback** → no usable LLM key; expected behavior (see
  §5).
- **Frontend "Unable to reach the analysis service"** → backend not running on
  port 8000 (the dev proxy targets `127.0.0.1:8000`).
- **MCP tool "not found" with no traceback** → server failed at import; run the
  §8 smoke test.

---

*This guide, plus `FRICTION_LOG.md`, is the "fill a real gap in the public
developer documentation" deliverable. It is honest about what took three tries,
so the next contributor does not repeat them.*
