# SuperDocs — Step-by-Step Deployment

This is an ordered, copy-paste deployment runbook for all three parts of the
repo (all on the single `main` branch):

| Part | Folder | What it is | Where it runs |
|---|---|---|---|
| Backend | `backend/` + `backend.Dockerfile` | FastAPI + pgvector service, MCP servers | Render / Railway / Fly / any VPS (needs a DB) |
| Frontend | `frontend/` | Product React (Vite) app | Vercel / Netlify (static) |
| Portfolio | `superdocs-portfolio/` | Next.js case-study site | Vercel (uses `rootDirectory`) |

> Start with **Part 0 (local)** to prove the app runs, then deploy the pieces.
> Order matters: database → backend → frontend → portfolio → CORS → go-live.

---

## Part 0 — Local run (do this first)

Prove the app works on your machine before paying for anything.

```bash
# 1. Backend dependencies
python -m venv .venv
source .venv/Scripts/activate        # Windows Git Bash; macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. Database (PostgreSQL + pgvector) — Docker Desktop must be running
docker compose up -d
docker exec superdocs-postgres pg_isready -U superdocs -d superdocs   # wait for "accepting connections"

# 3. Migrations + env
alembic upgrade head
cp .env.example .env                 # fill in keys you have (optional; app runs without them)

# 4. Backend (terminal 1)
uvicorn backend.app.main:app --reload      # -> http://127.0.0.1:8000/docs

# 5. Frontend (terminal 2)
cd frontend && npm install && npm run dev  # -> http://localhost:5173
```

Health check:

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok","database":"connected"}
```

If the DB is down, `/health` returns `"database":"unavailable"` — the API still
starts, but anything touching storage fails.

---

## Part 1 — Database

You need PostgreSQL **with the `pgvector` extension**. Options:

- **Render managed Postgres** — choose the plan that includes **Pgvector**.
- **Supabase / Neon** — enable the extension manually:
  ```sql
  CREATE EXTENSION IF NOT EXISTS vector;
  ```

Copy your connection string (format `postgresql://USER:PASSWORD@HOST:PORT/DB`).

> The `vector` extension must exist **before** the migration that creates the
> `vector` columns runs — so enable it first, then run migrations.

---

## Part 2 — Backend

### 2a. Environment variables

Set these in your hosting provider's environment UI (never commit them):

| Variable | Required | Notes |
|---|---|---|
| `APP_ENV` | yes | `production` (disables the `/debug/keys` endpoint) |
| `DATABASE_URL` | yes | Your managed pgvector Postgres URL from Part 1 |
| `CORS_ORIGINS` | yes | Comma-separated frontend origin(s); see Part 6 |
| `OPENAI_API_KEY` | no | LLM backend (or use `LLM_API_KEY` + `LLM_BASE_URL`) |
| `LLM_API_KEY` + `LLM_BASE_URL` | no | Any OpenAI-compatible endpoint |
| `SUPERDOCS_API_KEY` | no | Only for the built-on-SuperDocs export features |
| `SUPERDOCS_API_BASE` | no | Defaults to `https://api.superdocs.app` |
| `UPLOADS_DIR` | no | Where uploaded docs are stored; defaults to `<repo>/uploads`. Point it at a persistent volume in production |

### 2b. Deploy via Docker (works on any VPS / Docker host)

The repo includes `backend.Dockerfile` and `.dockerignore`.

```bash
# Push the image to a registry (Docker Hub / GHCR), or run on the VPS directly.
docker build -f backend.Dockerfile -t yourname/superdocs-backend:latest .
```

Run it:

```bash
docker run -d --name superdocs \
  -p 8000:8000 \
  -e APP_ENV=production \
  -e DATABASE_URL="postgresql://USER:PASSWORD@HOST:PORT/DB" \
  -e CORS_ORIGINS="https://your-app.vercel.app" \
  -v superdocs_uploads:/app/uploads \
  yourname/superdocs-backend:latest
```

- The container runs `alembic upgrade head` on startup, then starts uvicorn.
- `-v superdocs_uploads:/app/uploads` persists uploaded documents across restarts.
- Append `-e OPENAI_API_KEY=...` etc. as needed.

### 2c. Deploy via Render (easiest, no Docker needed)

1. **New → Web Service**, connect your repo.
2. **Root directory:** `.`
3. **Build command:** `pip install -r requirements.txt`
4. **Start command:** `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
5. Add the env vars from §2a.
6. **Migrations:** a `Procfile` at the repo root runs `alembic upgrade head`
   before starting uvicorn, so you never deploy without the schema. Render runs
   the Procfile `web` command automatically. (No Procfile? set Start Command to
   `alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.)
7. Deploy. Render gives you an HTTPS URL.

> Render's free/cheap plans run a **single process** — that matches the single
> in-memory file-watcher design (documented in the write-up).

### 2d. Verify the backend

```bash
curl https://YOUR-BACKEND/health
# {"status":"ok","database":"connected"}
curl https://YOUR-BACKEND/openapi.json
```

---

## Part 3 — Frontend (product app)

1. Build with the backend URL baked in:
   ```bash
   cd frontend
   VITE_API_URL=https://YOUR-BACKEND npm run build
   # Windows PowerShell:
   #   $env:VITE_API_URL="https://YOUR-BACKEND"; npm run build
   ```
2. Vercel: **Add New Project → import repo → Root Directory = `frontend`**.
   Add NODE_VERSION **20** (there is a `.nvmrc`). Build command runs
   automatically. Set `VITE_API_URL` as an env var in Vercel.
3. Netlify / any static host: upload the `frontend/dist/` folder and enable
   SPA fallback to `index.html` for client routes.

---

## Part 4 — Portfolio (Next.js case-study site)

The portfolio is now a **subfolder** of this repo, so on Vercel you set the
project root to it:

1. **Vercel → Add New Project → import the same repo.**
2. **Root Directory = `superdocs-portfolio`**  → Vercel auto-detects Next.js.
3. Add NODE_VERSION **20** (or rely on the `.nvmrc`).
4. Deploy. It is static-only — no backend, no env vars needed.

Local check:

```bash
cd superdocs-portfolio
npm install && npm run build   # routes: / , /use-cases , /writeup
```

---

## Part 5 — CORS (the most common deploy mistake)

The backend rejects browser calls from origins it does not trust. Set
`CORS_ORIGINS` to **exactly** the frontend origin(s) (scheme + host + port):

```bash
CORS_ORIGINS=https://your-app.vercel.app
# multiple origins are comma-separated:
# CORS_ORIGINS=https://your-app.vercel.app,https://www.your-app.vercel.app
```

Never use `*` together with credentials — set the real origin.

---

## Part 6 — Wire the frontend to the backend

Two valid setups:

- **Different hosts (recommended):** frontend on Vercel, backend on Render.
  Set `VITE_API_URL=https://YOUR-BACKEND` in the frontend build, and set
  `CORS_ORIGINS=https://your-app.vercel.app` on the backend.
- **Same origin (single domain):** serve `frontend/dist/` next to the API on
  the backend host; leave `VITE_API_URL` unset (falls back to `/api`) and set
  `CORS_ORIGINS` to that one origin.

---

## Part 7 — Production MCP

MCP servers run over stdio *wherever the backend code is importable*. Point
that process at the production `DATABASE_URL`, then register it in your agent:

```json
{
  "mcpServers": {
    "superdocs": { "command": "python", "args": ["-m", "backend.app.mcp_server"] }
  }
}
```

---

## Part 8 — Go-live checklist

- [ ] `APP_ENV=production`
- [ ] `alembic upgrade head` ran against the managed DB (or the container did it)
- [ ] `CORS_ORIGINS` set to the frontend origin(s)
- [ ] `curl /health` → `{"status":"ok","database":"connected"}`
- [ ] `curl /debug/keys` → `"disabled in production"`
- [ ] Frontend rebuilt with `VITE_API_URL` and deployed
- [ ] Portfolio deployed with `rootDirectory = superdocs-portfolio`
- [ ] Uploaded docs persist (an `UPLOADS_DIR` volume is mounted)
- [ ] LLM key chosen deliberately (or none, per the README precedence)
- [ ] Secrets exist only in the hosting env; `.env` is not in git

---

## Common failure, one-line fixes

| Symptom | Fix |
|---|---|
| `"database":"unavailable"` | DB down, wrong `DATABASE_URL`, or `vector` extension missing → run `CREATE EXTENSION vector;` first |
| `type "vector" does not exist` | You used a plain `postgres` image/Db → use pgvector-enabled one (see Part 1) |
| Browser CORS error | `CORS_ORIGINS` missing the exact frontend origin (Part 5) |
| Frontend 404s on refresh | Enable SPA fallback to `index.html` |
| Portfolio 404 | Set Vercel `rootDirectory = superdocs-portfolio` |
| Renders 1 worker warning | Intentional; single-process watcher (see write-up Limitations) |
