# SuperDocs — Agentic Document Intelligence Platform

An agentic system that owns a pile of related documents end to end: it
understands them, examines them against rules you define, and stays alive as
new documents arrive. Every claim in its output traces to the exact place in
the sources it came from. A human gates every commit; a machine can drive
the whole flow.

Built for the SuperDocs engineering assessment (Task 1), with two builds on
the SuperDocs API (Task 2).

See [PROGRESS.md](PROGRESS.md) for every assumption and design decision,
and [USE_CASES.md](USE_CASES.md) for where this sells.

## Tech Stack

- Python 3.10
- FastAPI
- React
- Vite
- PostgreSQL 16
- Docker Compose
- pytest
- ESLint

## Architecture

```text
Upload ──► Extract ──► Analyze (LLM) ──► Evidence ──► Deliverable
                │             │                            ▲
                │             └── Vector index              │
                ▼                                          │
        Checkpoints (resume)                    Rules ──► Findings ──► Human gate
                                                        │
                                          File watcher ─┘ (incremental updates)

MCP server: the same flow, driven by a program.
```

**Key properties**

- **Visible stages:** run state (`INGEST → EXTRACT → ANALYZE → REVIEW →
  COMPLETE`) is persisted and queryable at every step.
- **Resumable:** each document is checkpointed after extraction and after
  analysis. Kill the process mid-run; restart picks up where it left off.
- **Human gate:** runs pause in `REVIEW`; approve/reject is an explicit API
  operation (and an MCP tool). Rejecting one finding does not discard the rest.
- **Grounded output:** deliverables link every claim to evidence records with
  character offsets into the source text. Unlocatable excerpts store NULL
  offsets rather than fabricated locations.
- **Graceful degradation:** no OpenAI key → deterministic analysis fallback;
  no pgvector → keyword-overlap search; no watchdog → polling file watcher.
- **Cost visibility:** per-stage timings, model name, token counts, and
  estimated cost are recorded on every run.

### LLM configuration

The system works with or without an API key:

| `OPENAI_API_KEY` | Behavior |
|---|---|
| set | GPT-backed analysis, semantic embeddings, LLM-structured deliverables |
| empty | Deterministic heuristics (real summaries/claims, hash embeddings) |

Tests force the key to empty, so the full suite runs without spending money.

## Project Structure

```text
SuperDocs/
├── backend/
│   ├── app/
│   └── tests/
├── frontend/
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js
- npm
- Docker Desktop
- Git

### Install Dependencies

Create and activate the Python virtual environment:

```bash
python -m venv .venv
source .venv/Scripts/activate
```

Install backend dependencies:

```bash
pip install -r requirements.txt
```

Install frontend dependencies:

```bash
cd frontend
npm install
cd ..
```

### Environment

Create the local environment file:

```bash
cp .env.example .env
```

The local database connection is configured through `DATABASE_URL`.

### Database

Start PostgreSQL:

```bash
docker compose up -d
```

Check the database container:

```bash
docker compose ps
```

Verify PostgreSQL is accepting connections:

```bash
docker exec superdocs-postgres pg_isready -U superdocs -d superdocs
```

PostgreSQL runs on port `5432` inside the container and is exposed on port `5433` on the host.

### Run the Backend

Start the FastAPI development server:

```bash
uvicorn backend.app.main:app --reload
```

API:

`http://127.0.0.1:8000`

Swagger documentation:

`http://127.0.0.1:8000/docs`

OpenAPI specification:

`http://127.0.0.1:8000/openapi.json`

Health check:

`http://127.0.0.1:8000/health`

### Run the Frontend

From the project root:

```bash
cd frontend
npm run dev
```

Frontend:

`http://localhost:5173`

## Testing

Run the backend test suite from the project root (PostgreSQL must be up):

```bash
pytest
```

Tests always run without live API keys — `conftest.py` scrubs
`OPENAI_API_KEY` / `SUPERDOCS_API_KEY` before any backend import, so the
deterministic fallbacks are exercised and nothing is billed.

## MCP Server (machine interface)

The whole flow — including the human gate — is drivable by a program over
MCP (stdio). Configure it in Claude Code / Cursor:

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

Tools: `create_run`, `upload_document`, `process_run`, `approve_run`,
`reject_run`, `list_findings`, `resolve_finding`, `generate_deliverable`,
`get_deliverable`, `search_documents`, `get_run`, `list_rules`,
`create_rule`, `evaluate_rules`.

A second MCP server ships as a standalone agent skill:
`python -m backend.app.agent_skills.report_writer` exposes `write_report`,
which turns raw research text into a structured, exportable report.

## Core API Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/runs` | Create a run |
| GET | `/runs/{id}` | Run status incl. stage + cost |
| POST | `/runs/{id}/process` | Extract → analyze → evidence → deliverable |
| POST | `/runs/{id}/approve` | Human gate: approve |
| POST | `/runs/{id}/reject` | Human gate: reject |
| GET/POST | `/runs/{id}/conflicts` | List / detect cross-document conflicts |
| GET/POST | `/runs/{id}/deliverable` | Grounded report with evidence links |
| POST | `/runs/{id}/search` | Semantic search within a run |
| POST | `/runs/{id}/watch` | Watch a directory; new files update incrementally |
| POST | `/documents` | Upload documents into a run |
| CRUD | `/rules`, `/findings` | Rule sets and findings resolution |

Interactive docs: `http://127.0.0.1:8000/docs`

## Builds on SuperDocs (Task 2)

1. **SOP-revision training packet generator**
   (`backend/app/services/sop_training_packet.py`) — diffs SOP revisions,
   generates role-specific delta-only handouts, quizzes, and attestation
   forms; exports via the SuperDocs API as PDF per role.
2. **Agent "report writer" skill**
   (`backend/app/agent_skills/report_writer.py`) — MCP skill that turns any
   agent's research output into a structured, exportable SuperDocs document.

## Frontend Build

Create a production build:

```bash
cd frontend
npm run build
```

## Environment Variables

The `.env` file is used for local configuration.

Example:

```env
APP_ENV=development
DATABASE_URL=postgresql://superdocs:superdocs_dev@localhost:5433/superdocs
OPENAI_API_KEY=
SUPERVISOR_API_KEY=
```

`.env` is ignored by Git and should never be committed.

## Declared Input Set

Accepted formats: `.txt`, `.md`, `.pdf`, `.docx`, `.html`, `.csv`, `.json`.
Domain: any corpus of *related* documents that describe one reality
(contracts + amendments, plans + status reports, loan files). A second run
means different documents inside this declared set.

## Development Notes

- Assumptions and design decisions are logged in [PROGRESS.md](PROGRESS.md).
- The migration chain should render linearly via `alembic history`; verify
  after pulling if migrations were reordered.
- Never commit `.env`; keys are read from environment only and never logged.
