# Deploying SuperDocs

This guide walks you from a local dev environment to a production deployment of
all three deployable parts:

1. **Backend** — FastAPI + PostgreSQL (pgvector). The only part that needs a
   real database.
2. **Frontend** — the React app, compiled to static files.
3. **Portfolio** — the Next.js case-study site (optional; independent).

Two mentally helpful facts before you start:

- **The backend is self-hostable anywhere** that can run Python and reach a
  PostgreSQL/pgvector database. It does not need Docker in production (Docker
  is just for the local DB).
- **The frontend is a static build** and can sit on any static host (Vercel,
  Netlify, an S3 bucket). It talks to the backend over HTTP.

---

## 1. Decide the topology

Recommended (cheap, robust):

```
        ┌─────────────┐   HTTPS    ┌──────────────┐   same-origin/HTTPS   ┌────────────────┐
User ──►│  Frontend   │ ──────────►│    Backend   │ ────────────────────► │ PostgreSQL+      │
        │ (Vercel)    │  /api      │ (Render/Railway/Fly/VPS)  (pgvector)│ pgvector (managed)│
        └─────────────┘            └──────────────┘                      └────────────────┘
```

- **Backend:** Render / Railway / Fly.io / a VPS running `uvicorn`.
- **Database:** a managed PostgreSQL with the `pgvector` extension (Render's
  managed Postgres, Supabase, Neon with the pgvector extension enabled).
- **Frontend:** Vercel / Netlify (static).

---

## 2. Database

You need PostgreSQL **with pgvector**. Options:

- **Render managed Postgres** — select the "Pgvector" option in the plan.
- **Supabase / Neon** — enable the `vector` extension:
  ```sql
  CREATE EXTENSION IF NOT EXISTS vector;
  ```

Connection string format:

```
postgresql://USER:PASSWORD@HOST:PORT/DBNAME
```

Run migrations once against it:

```bash
DATABASE_URL="postgresql://USER:PASSWORD@HOST:PORT/DBNAME" alembic upgrade head
```

> The `pgvector` extension must exist *before* the migration that creates the
> `vector` columns runs.

---

## 3. Backend

### 3a. Environment variables

Set all of these in the hosting provider's env UI:

| Variable | Required | Notes |
|---|---|---|
| `APP_ENV` | yes | `production` (disables `/debug/keys`) |
| `DATABASE_URL` | yes | Managed pgvector Postgres URL |
| `CORS_ORIGINS` | yes | Comma-separated frontend origin(s), e.g. `https://your-app.vercel.app` |
| `OPENAI_API_KEY` / `LLM_API_KEY` + `LLM_BASE_URL` | no | LLM backend (see README precedence) |
| `SUPERDOCS_API_KEY` | no | Only needed for the built-on-SuperDocs export features |
| `SUPERDOCS_API_BASE` | no | Defaults to `https://api.superdocs.app` |

### 3b. Render (recommended, easiest)

1. Create a **Web Service** pointed at your repo.
2. **Root directory:** `.`  ·  **Build command:**
   ```bash
   pip install -r requirements.txt
   ```
   **Start command:**
   ```bash
   uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
   ```
3. Add the environment variables from §3a.
4. Deploy. Render provides an HTTPS URL automatically.

### 3c. VPS / Docker (alternative)

To containerize the backend, add this `backend.Dockerfile`:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Build & run:

```bash
docker build -f backend.Dockerfile -t superdocs .
docker run -p 8000:8000 --env-file prod.env superdocs
```

### 3d. Verify

```bash
curl https://YOUR-BACKEND/health
# {"status":"ok","database":"connected"}

curl https://YOUR-BACKEND/openapi.json   # API docs
```

---

## 4. Frontend (product app)

1. Build with the backend URL baked in:
   ```bash
   cd frontend
   VITE_API_URL=https://YOUR-BACKEND npm run build
   ```
   (On Windows PowerShell: `$env:VITE_API_URL="https://YOUR-BACKEND"; npm run build`)
2. The backend serves the `/api` path itself, but the frontend only calls the
   root URL plus your API path. To keep it simple, set `VITE_API_URL` to the
   full backend URL, and the app will call `${VITE_API_URL}/runs`, etc.

   **OR** — if you want a single origin — serve the built `frontend/dist/`
   folder from the same host as the backend (next to `/api`). Then leave
   `VITE_API_URL` unset (falls back to `/api`) and set `CORS_ORIGINS` to that
   same origin.

3. Deploy the `dist/` folder to Vercel / Netlify / any static host.

---

## 5. Portfolio (Next.js, optional)

The case-study site is independent and does not call the backend:

```bash
cd superdocs-portfolio
npm run build
```

Deploy the `superdocs-portfolio` directory to Vercel (it is already a clean
Next.js build — see Vercel's Next.js docs).

---

## 6. CORS — the most common deploy mistake

The backend rejects browser requests from an origin it does not trust. Make
sure `CORS_ORIGINS` contains **exactly** the frontend origin (scheme + host +
port), e.g.:

```
CORS_ORIGINS=https://your-app.vercel.app
```

For multiple origins, comma-separate them. There is no `*` with credentials —
set the real origin.

---

## 7. Go-live checklist

- [ ] `APP_ENV=production`
- [ ] `DATABASE_URL` points at managed pgvector Postgres; `alembic upgrade head` ran
- [ ] `CORS_ORIGINS` set to the deployed frontend origin(s)
- [ ] `/debug/keys` returns `disabled in production`
- [ ] Frontend rebuilt with `VITE_API_URL` and deployed
- [ ] `/health` returns `"database":"connected"`
- [ ] Secrets are only in the hosting env, never committed; `.env` is not in git
- [ ] LLM key (or none) chosen deliberately per the README precedence
- [ ] MCP servers work against the deployed repo (see README)

---

## 8. Production MCP usage

MCP servers run over stdio, so they must live **where the backend code can be
imported** and configured to point at the production DB. Point a deployment's
`DATABASE_URL` at production, then register the same commands from the README
(`python -m backend.app.mcp_server`, etc.) in your agent's MCP config.
