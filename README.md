# SuperDocs

**Agentic Document Intelligence** — a web platform + machine-interface (MCP)
that owns a pile of *related* documents end to end. It understands them,
examines them against the rules you define, and stays alive as new documents
arrive. Every claim in its output traces to the exact place in its sources, and
a human gates every commit.

Built for the **SuperDocs Engineering Assessment** (Task 1) with two builds on
the SuperDocs API (Task 2) and five extra features from the open task list.

---

## The idea in one line

Upload a pile of related documents ➜ the system extracts, analyzes, and
produces an **evidence-grounded deliverable** ➜ you review and approve it,
claim-by-claim.

Key properties:

- **Visible, resumable stages** — `INGEST → EXTRACT → ANALYZE → REVIEW →
  COMPLETE`, persisted and queryable at every step. Kill a run mid-flight;
  restart picks up where it left off.
- **Human gate** — runs pause for review. Approve/reject is an explicit API
  call and an MCP tool; rejecting one finding never discards the rest.
- **Grounded output** — every claim links to evidence records with offsets
  into the source text. Unlocatable excerpts store `NULL` offsets rather than
  fabricating a location.
- **Graceful degradation** — works with or without an LLM key (see below).
- **Cost visibility** — per-stage timing, model, token counts, and estimated
  cost on every run.

---

## The three apps in this repo

| Directory | What it is |
|---|---|
| `backend/` | FastAPI + SQLAlchemy + pgvector service, MCP servers, agent skills |
| `frontend/` | The **product** React (Vite) app |
| `superdocs-portfolio/` | The separate **case-study portfolio** (Next.js) |

---

## Tech stack

`Python 3.10 · FastAPI · SQLAlchemy · pgvector · LangGraph · MCP (Model Context
Protocol) · React 19 · Vite · PostgreSQL 16 (pgvector) · Docker Compose · pytest`

**LLM backends** are resolved in precedence order:

1. A GitHub Copilot token reused from `opencode` — **free**.
2. Any OpenAI-compatible endpoint via `LLM_API_KEY` / `LLM_BASE_URL`.
3. Paid OpenAI via `OPENAI_API_KEY`.

**No key?** The system runs on honest deterministic fallbacks (real summaries,
keyword evidence, hash embeddings) — and tests always run this way, so the
suite never spends money.

---

## Quickstart

Prerequisites: Python 3.10+, Node.js 18+, Docker Desktop.

```bash
# 1. Backend dependencies
python -m venv .venv
source .venv/Scripts/activate      # Windows (Git Bash)
pip install -r requirements.txt

# 2. Database (PostgreSQL + pgvector)
docker compose up -d
docker exec superdocs-postgres pg_isready -U superdocs -d superdocs   # -> accepting connections

# 3. Migrations + environment
alembic upgrade head
cp .env.example .env               # then fill in keys you have (see .env.example)

# 4. Backend (terminal 1)
uvicorn backend.app.main:app --reload     # http://127.0.0.1:8000/docs

# 5. Frontend (terminal 2)
cd frontend && npm install && npm run dev # http://localhost:5173
```

Health check:

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok","database":"connected"}
```

> PostgreSQL must be the `pgvector/pgvector:pg16` image (already pinned in
> `docker-compose.yml`) — a stock `postgres` image fails with
> "type vector does not exist". See `docs/FRICTION_LOG.md` entry 3.

---

## Testing

PostgreSQL must be up. From the repo root:

```bash
pytest -q
# frontend
cd frontend && npm run lint && npm run build
```

Tests scrub `OPENAI_API_KEY` / `SUPERDOCS_API_KEY` (in `conftest.py`) so they
exercise deterministic fallbacks and never bill anything.

---

## Machine interface (MCP)

The whole flow — including the human gate — is drivable by a program over MCP.
Configure one of these servers in Claude Code / Cursor / opencode:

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

**Available MCP servers:**

| Server | Command | Tools |
|---|---|---|
| Core platform | `python -m backend.app.mcp_server` | `create_run`, `upload_document`, `process_run`, `approve_run`, `reject_run`, `list_findings`, `resolve_finding`, `generate_deliverable`, `search_documents`, rules |
| Report writer | `python -m backend.app.agent_skills.report_writer` | `write_report`, `write_report_with_template` |
| Doc maintainer | `python -m backend.app.agent_skills.doc_maintainer` | `maintain_document`, `report_maintenance` |

---

## What was built ON SuperDocs (the API contract)

Everything below implements the SuperDocs four-call contract
(`upload → chat → approve → export`) through
`backend/app/services/superdocs_client.py`.

| Build | Path |
|---|---|
| SOP-revision training packets (Task 2) | `backend/app/services/sop_training_packet.py` |
| Agent report-writer MCP skill (Task 2) | `backend/app/agent_skills/report_writer.py` |
| **Coding-agent doc-maintenance skill (F1)** | `backend/app/agent_skills/doc_maintainer.py` |
| **Legal template pack (F2)** | `backend/app/template_packs/legal/` |
| **Developer guide + friction log (F3)** | `docs/DEVELOPER_GUIDE.md`, `docs/FRICTION_LOG.md` |
| **Integration postmortem (F4)** | `docs/INTEGRATION_POSTMORTEM.md` |
| **Bounded-run honest report (F5)** | `backend/app/services/bounded_run.py` |

The F1–F5 features come from the open task list — see
`docs/FRICTION_LOG.md` for how each stayed "build ON SuperDocs, never a copy".

---

## Project structure

```text
SuperDocs/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers
│   │   ├── agents/         # LangGraph document workflow
│   │   ├── agent_skills/   # MCP agent skills (report_writer, doc_maintainer)
│   │   ├── template_packs/ # Legal template pack
│   │   ├── services/       # extraction, orchestrator, vectors, SuperDocs client
│   │   │   └── bounded_run.py
│   │   ├── models/ schemas/ core/ db/
│   │   ├── main.py         # FastAPI app
│   │   └── mcp_server.py   # MCP stdio server
│   └── tests/
├── frontend/               # product React app
├── superdocs-portfolio/    # case-study portfolio (Next.js)
├── docs/                   # developer guide, friction log, postmortem
├── alembic/                # migrations
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

---

## Deployment

- **[`docs/DEPLOYMENT_GUIDE.md`](docs/DEPLOYMENT_GUIDE.md)** — the complete,
  beginner-friendly walkthrough (Render + Vercel, every click and paste-in
  value, with troubleshooting).
- **[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)** — the condensed ordered runbook
  (all three parts: database, backend, frontend, portfolio, + go-live checklist).

## License / status

Assessment deliverable. Internal use — not for commercial redistribution.
