# SuperDocs — Complete Deployment Guide

This guide explains — in full, step by step — how to put the SuperDocs app on the
internet so anyone can use it. It assumes **no prior deployment experience**. Every
button, checkbox, and paste-in value is written out.

> **Reading time:** ~15 minutes. Follow in order. Everything builds on the step
> before it.

---

## What you are building

This repository contains **three separate apps**. Deployment = getting each one
live and making them talk to each other.

| App | Folder | What it is | Does it need a database? | Does it need an always-on server? |
|---|---|---|---|---|
| **Backend** | `backend/` | The API that stores + processes documents | ✅ Yes | ✅ Yes |
| **Frontend** | `frontend/` | The user interface (React app) that talks to the backend | ❌ No | ❌ No (just static files) |
| **Portfolio** | `superdocs-portfolio/` | Your case-study/resume website (Next.js) | ❌ No | ❌ No (just static files) |

Plus the **database** — PostgreSQL with the **pgvector** extension.

```
┌──────────────┐  HTTPS requests   ┌──────────────┐   SQL queries   ┌─────────────────┐
│  User's      │ ────────────────► │   Backend    │ ──────────────► │   PostgreSQL +   │
│  browser     │  run / upload /   │  (FastAPI)   │                 │   pgvector (DB)  │
│              │  approve ...      │  api...com   │                 │   (managed)      │
└──────┬───────┘                   └──────────────┘                 └─────────────────┘
       │   serves the frontend (static files) and portfolio
       ▼
   Vercel / Netlify
```

The frontend and portfolio are **static** — they are just files a browser can
open. They are hosted on cheap platforms (Vercel/Netlify) that serve files.
The **backend is the only part that needs a real, always-on server and a
database**, because it computes, stores data, and answers the frontend's API
calls.

---

## The recommended target (what you'll end up with)

| # | Thing | Platform | You get a URL like |
|---|---|---|---|
| 1 | Database | Render PostgreSQL | `postgresql://...` (internal, not a website) |
| 2 | Backend API | Render Web Service | `https://superdocs-backend.onrender.com` |
| 3 | Frontend | Vercel | `https://superdocs-frontend.vercel.app` |
| 4 | Portfolio | Vercel | `https://superdocs-portfolio.vercel.app` |

Two platforms are used because each is the easiest at its job:

- **Render** — easy managed PostgreSQL + an always-on server for the backend.
- **Vercel** — effortless static builds for the two frontends.

> You only need two free accounts: one on Render, one on Vercel. Both let you
> sign in with GitHub.

---

## Step 0 — First, prove it works locally (10–15 min)

Always validate locally before paying for anything. You need:
- Python 3.10+
- Node.js 20+
- Docker Desktop (for the local database)

```bash
# 1. Backend dependencies (from the repo root)
python -m venv .venv
source .venv/Scripts/activate        # Windows (Git Bash)
pip install -r requirements.txt

# 2. Start the local database (Docker Desktop must be running)
docker compose up -d
docker exec superdocs-postgres pg_isready -U superdocs -d superdocs
#   ... keep retrying until it prints "accepting connections"

# 3. Run database migrations + make your env file
alembic upgrade head
cp .env.example .env                 # optional: add keys; the app runs without them

# 4. Start the backend (terminal 1)
uvicorn backend.app.main:app --reload
#   -> open http://127.0.0.1:8000/docs

# 5. Start the frontend (terminal 2)
cd frontend
npm install
npm run dev
#   -> open http://localhost:5173
```

**Verify** the backend is healthy:

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok","database":"connected"}
```

If you see `"database":"unavailable"`, Docker isn't up, or the DB isn't ready.
Fix this here first — do not deploy a broken app.

---

## Step 1 — Create the database (Render PostgreSQL)

A database is a service that stores your data permanently. Your backend needs
PostgreSQL **plus** an extension called **pgvector** (which is what powers
document search).

1. Open **https://render.com** and sign in (use the **GitHub** button — easiest).
2. On the dashboard, click **New → PostgreSQL**.
3. **Region:** pick one close to you (e.g. `Frankfurt` or `Singapore`).
4. **Instance Type:** `Free` for testing (free databases sleep when unused; pick
   `Standard` later when it must stay always-on).
5. Click **Create Database**. Wait ~2 minutes.
6. Open the database's page. Copy the **Internal Database URL** — it looks like:
   ```
   postgresql://superdocs_user:XXXXXXXX@dpg-xxxxxxxx-xxxx-a.onrender.com:5432/superdocs
   ```
   **Save it somewhere private — this is a secret.** This is your `DATABASE_URL`.
7. **Enable pgvector.** On the database page open the **Shell** tab and run:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```

> ⚠️ **Critical:** pgvector **must** be enabled *before* the backend runs its
> schema migration, otherwise you get the error
> `type "vector" does not exist`. Do step 7 now, not later.

---

## Step 2 — Deploy the backend (Render Web Service)

The backend is the app's "engine". This is where all env vars and CORS live.

1. Back on Render, click **New → Web Service**.
2. **Connect repository** → pick your repo (`Abhay-SKulkarni123/SuperDocs`).
   If you don't see it, click **Configure account** first and give Render repo
   access.
3. **Name:** `superdocs-backend`.
4. **Root Directory:** leave as `.` (the repo root).
5. **Environment:** `Python 3` (Render auto-detects from `requirements.txt`).
6. **Build Command:**
   ```bash
   pip install -r requirements.txt
   ```
7. **Start Command:**
   ```bash
   uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
   ```
   > A `Procfile` in the repo root runs `alembic upgrade head` (the schema
   > migration) automatically on every boot, so you never deploy with a missing
   > schema. Render runs the Procfile `web` command, so you can leave Start
   > Command as uvicorn — migrations still happen. If your host ignores the
   > Procfile, use this as the Start Command instead:
   > ```bash
   > alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
   > ```
8. **Instance Type:** `Free` for testing.
9. Before creating, scroll to the **Environment** section and add these
   variables:

   | Key | Value |
   |---|---|
   | `APP_ENV` | `production` |
   | `DATABASE_URL` | (the Internal Database URL from Step 1) |
   | `CORS_ORIGINS` | `https://superdocs-frontend.vercel.app` — *update this to your real URL once Step 3 gives it; you can redeploy later* |
   | `OPENAI_API_KEY` | *(optional)* only if you want real LLM answers |
   | `SUPERDOCS_API_KEY` | *(optional)* only if you want the SuperDocs export features to work for real |
   | `UPLOADS_DIR` | *(optional)* leave blank → defaults to `/app/uploads`. Set later if you need uploaded files to survive restarts (see Notes below). |

10. Click **Create Web Service**. The first build takes a few minutes — watch the
    **Logs** tab.

### 2a. Verify the backend is alive

```bash
curl https://superdocs-backend.onrender.com/health
```

Expected:

```json
{"status":"ok","database":"connected"}
```

- `"database":"unavailable"` → wrong `DATABASE_URL`, DB asleep, or pgvector not
  enabled. Fix and redeploy.
- Page won't load at all → read the **Logs** tab for a Python traceback.

> **Notes for Render free tier**
> - Free web services **sleep after ~15 min** of no traffic and wake on the next
>   request (first load after sleeping is slow).
> - Free instances have **ephemeral disk** — if you need uploaded documents to
>   survive restarts, add a **Render Disk** (Settings → Disks) and set
>   `UPLOADS_DIR` to its mount path (e.g. `/data/uploads`).

---

## Step 3 — Deploy the frontend (Vercel)

The frontend is the graphical app users see. It's static, but it must know the
backend's URL so it knows who to call.

1. Open **https://vercel.com** and sign in with **GitHub**.
2. Click **Add New → Project**.
3. Import your repo (`Abhay-SKulkarni123/SuperDocs`).
4. Because the repo has several apps, you must tell Vercel **which folder**. Set:
   - **Root Directory:** `frontend`
   - Vercel auto-detects **Vite** / React and fills in:
     - **Build Command:** `npm run build`
     - **Output Directory:** `dist`
5. Add two **Environment Variables**:

   | Name | Value |
   |---|---|
   | `VITE_API_URL` | `https://superdocs-backend.onrender.com` (from Step 2) |
   | `NODE_VERSION` | `20` |

   > ⚠️ `VITE_API_URL` **must be set before the build**, because Vite bakes it
   > into the output at build time. If you add it later, you must redeploy.

6. Click **Deploy**. Wait for the build (under a minute).
7. Note your URL: `https://superdocs-frontend.vercel.app`.

### 3a. Update the backend's CORS

Now that you know the real frontend URL, go back to **Render → superdocs-backend
→ Environment** and set:

```
CORS_ORIGINS=https://superdocs-frontend.vercel.app
```

Then **Save** / redeploy the backend. This says to the backend: "I trust this
website, let it call me." This is the fix for the #1 "works locally, breaks when
deployed" problem.

---

## Step 4 — Deploy the portfolio (Vercel, second project)

The portfolio is a separate static site (your case-study page). It needs no
backend, no variables — it's fully self-contained.

1. **Vercel → Add New → Project** → import the **same** repo.
2. Set **Root Directory:** `superdocs-portfolio`.
3. Vercel auto-detects **Next.js**.
4. No environment variables needed.
5. **Deploy.** URL: `https://superdocs-portfolio.vercel.app`.

> Locally you can confirm what the site contains:
> ```bash
> cd superdocs-portfolio
> npm install && npm run build    # routes: / , /use-cases , /writeup
> ```

---

## Step 5 — Run the end-to-end test

1. Open `https://superdocs-portfolio.vercel.app` → the case-study site loads.
2. Open `https://superdocs-frontend.vercel.app` → the app UI loads.
3. In the frontend, **create a run** and **upload a document**. If it succeeds,
   the whole chain (frontend → backend → database) is working.
4. Open the browser **DevTools** (`F12`) → **Network** tab → reload. Every
   `/api/...` request should return `200`. A red CORS error means Step 3a is
   incomplete.

---

## Alternative: Deploy the backend with Docker (instead of a Web Service)

If you'd rather run the backend yourself (any VPS / any Docker host), the repo
already has everything:

```bash
# 1. Build the image (from the repo root)
docker build -f backend.Dockerfile -t superdocs-backend .

# 2. Run it (add the env vars and mount a volume for uploads)
docker run -d --name superdocs \
  -p 8000:8000 \
  -e APP_ENV=production \
  -e DATABASE_URL="postgresql://USER:PASS@HOST:PORT/DB" \
  -e CORS_ORIGINS="https://superdocs-frontend.vercel.app" \
  -v superdocs_uploads:/app/uploads \
  superdocs-backend
```

The Docker image **already runs `alembic upgrade head` on startup**, then starts
uvicorn with 2 workers. This is the most self-contained option — you don't run
migrations manually.

---

## Environment variables — explained

These are the "knobs" the app reads. They are secrets/settings, **never
committed to git** (there is a `.env.example` to copy from, and `.env` itself is
git-ignored).

| Variable | Required | What it does |
|---|---|---|
| `APP_ENV` | ✅ | `production` turns off the `/debug/keys` dev endpoint and hardens behaviour |
| `DATABASE_URL` | ✅ | Tells the backend where the database is (from Step 1) |
| `CORS_ORIGINS` | ✅ | Comma-separated list of website origins allowed to call the backend |
| `OPENAI_API_KEY` | ❌ | Paid LLM backend (the app also works for free without it) |
| `LLM_API_KEY` + `LLM_BASE_URL` | ❌ | Any OpenAI-compatible endpoint, e.g. LM Studio / Groq |
| `SUPERDOCS_API_KEY` | ❌ | For the built-on-SuperDocs export features |
| `SUPERDOCS_API_BASE` | ❌ | Defaults to `https://api.superdocs.app` |
| `UPLOADS_DIR` | ❌ | Where uploaded documents are stored (defaults to `<repo>/uploads`) |

**LLM precedence:** the app uses a GitHub Copilot token for free if present,
then `LLM_API_KEY`+`LLM_BASE_URL`, then `OPENAI_API_KEY`. With **no key at all**,
it runs on built-in fallbacks (real summaries, definite evidence extraction) so
it works and tests without spending money.

---

## What is CORS, really?

Browsers refuse to let a website call a different website unless the target
explicitly allows it. Your frontend (`...vercel.app`) calling your backend
(`...onrender.com`) is a "cross-origin" call. The backend must reply:

> "Yes, `https://superdocs-frontend.vercel.app` is allowed to talk to me."

That reply is configured by putting the origin in `CORS_ORIGINS`. If it's
missing or misspelled (including the `https://` and any port), the browser blocks
the call with a red error in the console.

---

## Go-live checklist

- [ ] `APP_ENV=production` on the backend
- [ ] `alembic upgrade head` has run (the Procfile / Docker does it automatically)
- [ ] pgvector extension enabled *before* migration
- [ ] `CORS_ORIGINS` set to the exact frontend origin
- [ ] `curl /health` → `{"status":"ok","database":"connected"}`
- [ ] Frontend built **with** `VITE_API_URL` and deployed
- [ ] Portfolio deployed with **Root Directory = `superdocs-portfolio`**
- [ ] Uploaded files persist (a volume / disk for `UPLOADS_DIR`)
- [ ] Secrets live only in hosting envs; `.env` is not in git

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `{"database":"unavailable"}` | Wrong `DATABASE_URL`, DB asleep, or pgvector missing | Check the env var; wake the free DB; run `CREATE EXTENSION vector;` *before* migrating |
| `type "vector" does not exist` | Used a plain Postgres without pgvector | Use a pgvector-enabled DB (Render "Pgvector" / Supabase / Neon) and enable the extension first |
| Browser red CORS errors | `CORS_ORIGINS` missing or misspelled | Set it to the exact `https://` frontend origin and redeploy |
| API returns `500` with "table/column" errors | Schema not migrated | Backend auto-runs migrations (Procfile/Docker); if skipped, run `alembic upgrade head` once |
| Frontend 404s on refresh | SPA fallback off | Enable "rewrite all to `/index.html`" on your static host |
| Portfolio loads but not the right site | Wrong Root Directory | Re-create the Vercel project with `rootDirectory = superdocs-portfolio` |
| Frontend talks to `localhost` | `VITE_API_URL` missing/before build | Set it and **redeploy** |
| Backend slow on first hit | Free tier sleeping | First request wakes it; upgrade to paid for always-on |

---

## Summary — the 8 actions, in one glance

1. Prove it runs **locally**.
2. Create the **database** (Render) and enable pgvector.
3. Deploy the **backend** (Render Web Service) with env vars.
4. Verify `/health` says database connected.
5. Deploy the **frontend** (Vercel, root `frontend`) with `VITE_API_URL`.
6. Set `CORS_ORIGINS` to the frontend URL and redeploy the backend.
7. Deploy the **portfolio** (Vercel, root `superdocs-portfolio`).
8. Run the **end-to-end test** in the browser.
