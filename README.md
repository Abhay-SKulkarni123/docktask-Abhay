<div align="center">

# SuperDocs

### Evidence-Grounded Document Analysis & Review

SuperDocs ingests a set of related documents, extracts **evidence**, analyzes it with the help of an LLM, and produces **reviewable, traceable findings and deliverables** — with a human gate before anything is finalized.

[**Live App**](https://docktask-abhay.vercel.app/) · [**Backend API**](https://superdocs-backend-ihun.onrender.com) · [**Portfolio**](https://docktask-abhay-portfolio.vercel.app) · [**GitHub**](https://github.com/Abhay-SKulkarni123/SuperDocs)

![Python](https://img.shields.io/badge/Python-3.10%2F3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React%2019-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%2016-4169E1?logo=postgresql&logoColor=white)
![pgvector](https://img.shields.io/badge/pgvector-2E7CF6?logo=postgresql&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js%2016-000000?logo=next.js&logoColor=white)
![Vite](https://img.shields.io/badge/Vite%208-646CFF?logo=vite&logoColor=white)
![Render](https://img.shields.io/badge/Render-46E3B7?logo=render&logoColor=black)
![Vercel](https://img.shields.io/badge/Vercel-000000?logo=vercel&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?logo=pytest&logoColor=white)

</div>

---

## 📦 What is SuperDocs?

SuperDocs is an **AI-assisted document analysis application**. Instead of being a generic chatbot, it treats documents as a *source of truth*:

- **Source documents** → **extracted evidence** → **analysis** → **findings** → **review** → **deliverable** → **approval/completion**.

Every claim the system produces is intended to trace back to a specific place in the source material. Evidence is stored with excerpt text and (where locatable) character offsets into the document. Outputs carry `[EVIDENCE:N]` markers so a reader can follow a finding straight to the evidence that supports it.

The system is designed to **degrade gracefully**: if no LLM key is configured, or a provider fails or hits a daily quota, it still produces a real, deterministic result instead of failing silently.

---

## 🔗 Links & Deployments

| Resource | Link |
|---|---|
| **Task 1 — Live App (Frontend)** | [https://docktask-abhay.vercel.app/](https://docktask-abhay.vercel.app/) |
| **Backend API (shared, Render)** | [https://superdocs-backend-ihun.onrender.com](https://superdocs-backend-ihun.onrender.com) |
| **Portfolio — case study & Task 2 live demos** | [https://docktask-abhay-portfolio.vercel.app](https://docktask-abhay-portfolio.vercel.app) |
| **Task 2 — Live Demo page** | [https://docktask-abhay-portfolio.vercel.app/task2](https://docktask-abhay-portfolio.vercel.app/task2) |
| **Task 3 — Use Cases** | [https://docktask-abhay-portfolio.vercel.app/use-cases](https://docktask-abhay-portfolio.vercel.app/use-cases) |
| **GitHub repository** | [https://github.com/Abhay-SKulkarni123/SuperDocs](https://github.com/Abhay-SKulkarni123/SuperDocs) |

**Deployment model, accurately:**

- **Task 1** has its own **frontend** (the live Vercel app) plus the shared **backend** on Render.
- **Task 2** is presented inside the **portfolio** (no separate frontend deployment) and calls the **same shared backend** on Render (`/training-packet` and `/report`).
- The **portfolio** is a static Next.js site (frontend only) — it has no separate backend of its own.

The interactive API documentation is served by the backend at `{base}/docs` (FastAPI / Swagger UI).

---

## 🎥 Proof of Work / Live Demo

The **Task 1 live app** is fully deployed. An evaluator can run a real end-to-end analysis:

1. **Create an analysis run** — `Analysis #…`
2. **Upload source documents** — drag & drop (PDF · TXT · MD · HTML · CSV · JSON)
3. **Start / Run the analysis** — walks the pipeline stages
4. **Ingest → Extract → Analyze → Review**
5. **Review findings** — inspect evidence, resolve findings, detect conflicts
6. **Generate the deliverable** — a grounded report with an Evidence Register
7. **Approve or reject** the analysis (the human gate)
8. **Ask SuperDocs** — run-scoped Q&A grounded in the run's documents and evidence

The **Task 2 demo** on the portfolio page is also live: paste **old vs. new SOP** text to generate role-specific training packets (with quiz + attestation), or paste messy research to generate a structured report — both through the deployed backend, using deterministic fallbacks that need no external API keys.

---

## 🧩 Engineering Assessment

This repository is built for the **SuperDocs engineering assessment** and is structured around three tasks, each with a distinct deliverable.

| Task | Demonstrates | Status |
|---|---|---|
| **Task 1** | An agentic document-analysis system (ingest → evidence → analysis → findings → review → deliverable → approval) | ✅ **Deployed** (frontend + backend live) |
| **Task 2** | Two builds **on** the SuperDocs API — SOP-revision training packet generator & a report-writer MCP skill | ✅ **Implemented** (live demos in the portfolio) |
| **Task 3** | Where the system sells — 10 real-world use cases with named buyer audiences | ✅ **Delivered** (research content page) |

Task 2 and Task 3 are real, but **they are not merged into Task 1**. Task 2 adds the two on-the-platform builds; Task 3 is a market/research deliverable (a content page — it is not a functional feature of the application).

---

## 💡 Why SuperDocs?

The engineering problem this addresses is the gap between **raw documents** and **usable analysis**:

- **Turning a document pile into structured analysis** — extraction, evidence, findings, and a deliverable that a reviewer can actually act on.
- **Evidence-grounded findings** — claims point back to concrete evidence records rather than standing on their own.
- **Traceability** — `[EVIDENCE:N]` markers and stored offsets make outputs auditable.
- **Reviewability** — the pipeline intentionally **pauses for a human gate**; nothing is finalized without explicit approval.
- **Resilience** — deterministic fallbacks mean the system still works meaningfully when an LLM is unavailable, hits a quota, or a provider fails.
- **Controlled generation** — deliverable context and token budgets keep requests within provider limits.

---

## ✨ Key Features

**Analysis & evidence**

- Analysis **runs** with a visible, persisted stage lifecycle (`INGEST → EXTRACT → ANALYZE → REVIEW → COMMIT → COMPLETE`)
- Document **upload** and ingestion with text extraction
- **Evidence extraction** — claim + excerpt + `start_offset`/`end_offset` where locatable
- **Evidence Register** — a deterministic table in every deliverable mapping `[EVIDENCE:N]` → source document, claim, excerpt

**Analysis & review**

- **LLM-assisted analysis** with an honest **deterministic fallback**
- **Findings** generated from rule failures and cross-document conflicts, each carrying its grounding `evidence_json`
- **Rules** — custom requirements evaluated against evidence
- **Conflict detection** between source documents
- **Human review gate** — approve / reject / resolve findings item-by-item

**Search & Q&A**

- **Run-scoped chat** ("Ask SuperDocs") with citations grounded in real evidence
- **Vector search** when embeddings are configured, with a **keyword/Jaccard fallback** otherwise

**Deliverables**

- Generated **reports** with executive summary, findings, and evidence register
- `[EVIDENCE:N]` traceability markers, preserved through sanitization
- Copy / export from the UI

---

## ⚙️ How It Works

```mermaid
flowchart LR
    A[Source Documents] --> B[Ingest]
    B --> C[Extract Evidence]
    C --> D[Analyze]
    D --> E[Review]
    E --> F[Deliverable]
    F --> G[Approval]
    G --> H[Complete]
```

- **Ingest** — documents are uploaded, validated by MIME type, and their text is extracted.
- **Extract** — evidence records are created from claims/key entities/summary, each with excerpt text and offsets where locatable.
- **Analyze** — the LangGraph analysis agent produces a structured `AnalysisResult` (summary, counts, entities); findings are generated from rule failures and conflicts.
- **Review** — the run pauses in `REVIEW`; a human reviews findings and can approve or reject.
- **Deliverable** — a grounded report is generated with an Evidence Register and `[EVIDENCE:N]` markers.
- **Approval** — the run is marked complete only after explicit approval.

The pipeline is **resumable**: rerunning continues from where a run left off rather than restarting.

---

## 🏗️ System Architecture

```mermaid
flowchart TB
    U[User] --> F[React Frontend]
    U --> P[Next.js Portfolio]
    F --> B[FastAPI Backend]
    P --> B
    B --> S[Services]
    S --> DB[(PostgreSQL + pgvector)]
    S --> LLM[LLM Provider<br/>OpenAI-compatible]
    S --> EMB[Embedding Provider<br/>optional]
    S --> MCP[MCP Servers<br/>core + agent skills]
    B --> AL[Alembic Migrations]
```

- **Frontend** — React 19 + Vite, talking to the API via same-origin `/api` (dev proxy to the backend).
- **Portfolio** — Next.js 16 + Tailwind CSS 4 + TypeScript; the case study that hosts the Task 2 live demos.
- **Backend** — FastAPI monolith with routers for runs, documents, rules, findings, search, training, report, and chat.
- **Database** — PostgreSQL 16 with the `pgvector` extension; **Alembic** migrations for schema.
- **LLM** — a provider-abstraction layer over any OpenAI-compatible endpoint; embeddings can be routed to an independent provider or reused conditionally.
- **MCP** — Model Context Protocol servers expose the flow to agents/tools.

A `.dockerignore` keeps the artifact builds lean; the backend ships as a Docker image and a Render `Procfile`.

---

## 🧱 Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Frontend | React 19 · Vite 8 · plain JSX | Product UI (Task 1) |
| Portfolio | Next.js 16 · Tailwind CSS 4 · TypeScript | Case study + Task 2 live demos |
| API | FastAPI · Pydantic v2 | REST endpoints + validation |
| Database | PostgreSQL 16 · pgvector · SQLAlchemy 2.0 | Persistence + vector search |
| Migrations | Alembic | Schema versioning |
| Workflow | LangGraph | Document analysis agent |
| LLM | OpenAI-compatible client (provider-configurable) | Analysis, chat, deliverable gen |
| Embeddings | Optional dedicated provider | Semantic search (falls back to keyword) |
| Agent interface | MCP (Model Context Protocol) | Programmatic / tool access |
| Testing | pytest · pytest-asyncio | Backend test suite |
| Deployment | Docker · Render · Vercel | Backend + static frontends |

The LLM is **provider-configurable** — `LLM_BASE_URL`/`LLM_API_KEY` can point at Groq, OpenRouter, OpenAI, or any OpenAI-compatible endpoint. SuperDocs is **not** tied to a single provider.

---

## 🧩 Core Modules

- **API layer** — `backend/app/api/` (runs, documents, rules, findings, search, training, report, chat)
- **Orchestrator / workflow** — `backend/app/services/orchestrator.py`, `backend/app/agents/workflow.py`
- **LLM service** — `backend/app/services/llm.py` (provider resolution, retry, fallback, sanitization)
- **Evidence extraction** — `backend/app/services/evidence_extraction.py`
- **Findings & rules** — `backend/app/services/finding_service.py`, `backend/app/services/rule_evaluation.py`
- **Search / vector store** — `backend/app/services/vector_store.py`
- **Deliverable generation** — `backend/app/services/deliverable_service.py`
- **Storage** — `backend/app/services/storage_service.py`
- **Agent skills** — `backend/app/agent_skills/` (`report_writer.py`, `doc_maintainer.py`)
- **Database layer** — `backend/app/models/`, `core/database.py`, `db/`

---

## 📁 Project Structure

```text
SuperDocs/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers
│   │   ├── services/       # orchestration, extraction, LLM, deliverable, search
│   │   ├── agents/         # LangGraph document workflow
│   │   ├── agent_skills/   # report_writer, doc_maintainer (MCP)
│   │   ├── models/ schemas/ core/ db/
│   │   ├── main.py         # FastAPI app
│   │   └── mcp_server.py   # MCP stdio server
│   └── tests/              # 24 test files, 268 tests
├── frontend/               # React (Vite) product app
├── superdocs-portfolio/    # Next.js case-study portfolio
├── alembic/               # database migrations
├── docker/                # postgres-init scripts (pgvector extension)
├── docker-compose.yml     # local PostgreSQL + pgvector
├── backend.Dockerfile     # production backend image
├── Procfile               # Render start (migrate then serve)
├── requirements.txt
└── .env.example           # environment template
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10+ (the local environment uses 3.10; the production Docker image uses 3.11)
- Node.js 20+ (frontend and portfolio `.nvmrc`)
- Docker Desktop (for local PostgreSQL + pgvector)

### Backend

```bash
# 1. Create a virtual environment and install dependencies
python -m venv .venv
source .venv/Scripts/activate        # Windows (Git Bash); use the matching activate for your shell
pip install -r requirements.txt

# 2. Start PostgreSQL + pgvector
docker compose up -d

# 3. Apply migrations
alembic upgrade head

# 4. Configure environment (copy template, fill in what you have)
cp .env.example .env

# 5. Run the API
uvicorn backend.app.main:app --reload     # http://127.0.0.1:8000/docs
```

### Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

> In development the Vite server proxies `/api/*` to the backend at `http://127.0.0.1:8000` (stripping the `/api` prefix). Start the backend first.

### Portfolio (optional)

```bash
cd superdocs-portfolio
npm install
npm run dev        # http://localhost:3000
```

### Health check

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok","database":"connected"}
```

---

## 🌱 Development vs. Production

**Local development** runs the FastAPI server with `--reload`, a local Docker PostgreSQL, and the Vite dev server with its `/api` proxy.

**Production** runs the backend through the Render `Procfile`, which runs migrations on boot and then starts uvicorn:

```text
web: alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
```

The production backend image is built from `backend.Dockerfile` (Python 3.11, non-root user, `/health` health check, migrations on start).

---

## 🔐 Environment Configuration

Copy `.env.example` to `.env` and set values. All secrets stay in environment variables — none are committed.

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | ✅ | SQLAlchemy connection string (PostgreSQL + pgvector) |
| `APP_ENV` | ➖ | `development` or `production` |
| `OPENAI_API_KEY` / `LLM_API_KEY` / `LLM_BASE_URL` | ➖ | Chat backend (any OpenAI-compatible provider) |
| `EMBEDDING_API_KEY` / `EMBEDDING_BASE_URL` / `EMBEDDING_MODEL` | ➖ | Optional dedicated embeddings provider |
| `CORS_ORIGINS` | ➖ | Comma-separated allowed origins |
| `SUPERDOCS_API_KEY` | ➖ | For the built-on-SuperDocs features |
| `UPLOADS_DIR` | ➖ | Where uploaded documents are stored |
| `SUPERDOCS_DISABLE_COPILOT` | ➖ | Disable the optional Copilot backend (used by hermetic tests) |

If no LLM key is configured, the application runs on its **deterministic fallback** — the same path the test suite exercises.

---

## ✅ Testing

The backend has **24 test files / 268 tests** covering extraction, orchestration, rules, findings, evidence, search/vector fallbacks, deliverables, the report-writer skill, the SOP training packet, LLM retry/fallback, chat, database/health, CORS, production hardening, and report sanitization.

```bash
# Full backend suite (requires PostgreSQL up, per docker-compose.yml)
pytest -q

# Frontend
cd frontend && npm run lint && npm run build
```

The tests scrub API keys and set `SUPERDOCS_DISABLE_COPILOT=1`, so they run hermetically on deterministic fallbacks and never spend money.

> **Note on environmental failures:** a few tests (database connection, health check, vector-store paths) depend on a reachable PostgreSQL at `localhost:5433`. If that instance is unavailable in your environment, those specific tests report failure while the rest of the suite passes — this is an environment condition, not a code defect.

---

## 🛡️ Production Hardening

Verified in the implementation:

- **Provider-agnostic LLM** with a precedence chain and an honest deterministic fallback.
- **Dedicated, optional embeddings configuration** that decouples embeddings from chat; Groq-style chat providers don't break indexing.
- **Graceful missing-embeddings handling** — vector indexing is skipped and a keyword/Jaccard search fallback is used.
- **Robust JSON parsing** — recovers JSON from code fences, surrounding prose, nested braces, and trailing commas.
- **LLM retry classification** — retries transient rate limits but **not** exhausted daily quotas or invalid auth, falling back deterministically.
- **Deterministic fallback everywhere** — analysis, chat, deliverables, report structure, and doc maintenance all have honest non-LLM paths.
- **Deliverable context/token limits** (`DELIVERABLE_MAX_*`) bound prompt and output size.
- **Report sanitization** — strips reasoning/thinking leakage, drafting scaffolding, meta summaries, and repairs Markdown tables, while **preserving** `[EVIDENCE:N]` markers.
- **AI-degraded reporting** — runs record an `ai_degraded` flag when they fall back to deterministic processing.

---

## 🔒 Security & Production Considerations

Verified practices:

- Secrets provided exclusively via **environment variables**; no hardcoded API keys; `.env` is git-ignored.
- **Backend-only provider credentials** — keys never shipped to the frontend.
- **CORS restriction** — configurable allow-list of origins.
- **Upload validation** — MIME-type allow-list and content checks on document upload.
- **Pydantic input validation** on API payloads and FastAPI error handling.
- **Generated-report sanitization** before storage/display.

> This project does not implement authentication/authorization — it is not presented as an enterprise multi-tenant platform.

---

## 🧪 Task 2 — Builds on SuperDocs

Task 2 adds **two independent builds** on the SuperDocs API. Both are implemented, tested, and available as live demos.

### Build 1 — SOP Training Packet Generator

Compares **old vs. new SOP** revision text, extracts the **delta** (added / modified / removed items), and generates **role-specific training handouts** (operator, supervisor) with a **quiz** and **attestation**, exporting per-role PDFs.

- Backend: `backend/app/services/sop_training_packet.py`
- API: `POST /training-packet`
- Demo: `superdocs-portfolio/app/task2/page.tsx`

### Build 2 — Report Writer MCP Skill

An agent skill that turns messy research text into a **structured, headed, exportable report** — topic-agnostic, usable via MCP, chat, or the `/report` API, with a deterministic fallback.

- Backend: `backend/app/agent_skills/report_writer.py`
- API: `POST /report`, `POST /report/template`
- Demo: `superdocs-portfolio/app/task2/page.tsx`

> **Note:** these demos call the shared Render backend (`https://superdocs-backend-ihun.onrender.com`) and state they need **no external API keys** — each build uses its deterministic path.

---

## 🧪 Task 3 — Where This Sells

Task 3 is a **research deliverable**: **10 real-world use cases** with named buyer audiences, each describing the problem, the build, who buys it, and why. It is a static content deliverable (`superdocs-portfolio/app/use-cases/page.tsx`) — **not** a functional feature of the application. Buyers are described from market thinking only (no one was contacted).

---

## 🗺️ Roadmap

- ✅ **Task 1** — deployed agentic document-analysis system with evidence grounding and human gate
- ✅ **Task 2** — SOP training packet generator and report-writer MCP skill (live demos)
- ✅ **Task 3** — use-case research deliverable
- 🚧 **Live data verification** — confirm the SuperDocs public API behavior against a live key (currently inferred)
- 🔜 **Persistent file watcher** — the current watcher is in-memory; a durable variant would survive restarts
- 🔜 **Vector-search-by-default** — enable semantic search out of the box when embeddings are configured
- 🔜 **Documentation** — restore a developer guide / deployment runbook (removed from this branch)

---

## 👤 Author

**Abhay S Kulkarni** · [GitHub — Abhay-SKulkarni123](https://github.com/Abhay-SKulkarni123)

---

<sub>Assessment deliverable. Documentation current as of the state of this repository. URLs reflect the deployments referenced in the codebase.</sub>
