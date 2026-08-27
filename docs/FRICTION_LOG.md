# Developer Friction Log — SuperDocs

This is the scratch record kept while working through SuperDocs as a newcomer:
what was misunderstood, which error messages were unhelpful, what took three
attempts, and what the documentation implied but did not say. It accompanies
`DEVELOPER_GUIDE.md`, and it is submitted as heavily as that guide.

> How to read this: each entry names a real friction point, shows the symptom
> the newcomer sees, and states the root cause. If a problem was later fixed in
> the guide, the entry says where.

---

## 1. A 484-page spec is not a starter task

**Symptom:** Opening `SuperDocs-Open-Task-List.pdf` to "pick anything that
pulls you" yields analysis paralysis — 484 pages, nine families, ~130
S1-band cards.

**Root cause:** No page-1 orientation to the mechanical parts (band meanings
are a later page, routes are in a legend on page 2, and the "build ON
SuperDocs" rule is buried in prose).

**Fix:** `docs/DEVELOPER_GUIDE.md` opens with a three-step orientation
(what SuperDocs is, the four-call contract, how to pick). The band legend is
quoted up front.

## 2. MCP over stdio is silent when it fails

**Symptom:** `python -m backend.app.mcp_server` prints nothing and exits 0,
and the client reports "tool not found" with no server-side trace.

**Root cause:** MCP stdio has no visual binding until a client speaks the
protocol; an import error in the server is swallowed by the subprocess to the
client's log, not to the terminal you ran.

**Fix:** `DEVELOPER_GUIDE.md` documents a one-line smoke test that sends a
synthetic `initialize` + `tools/list` over the protocol before blaming the
host, and where to look for the swallowed traceback.

## 3. pgvector demands more than "PostgreSQL 16"

**Symptom:** `docker compose up -d` gives you PostgreSQL, but creating a run
fails with "type vector does not exist".

**Root cause:** The README listed "PostgreSQL 16", but vector search needs the
`pgvector` extension. The stock `postgres:16` image does not ship it; you must
use `pgvector/pgvector:pg16`.

**Fix:** `docker-compose.yml` already pins `pgvector/pgvector:pg16`, but the
guide now says so explicitly and explains why (so a reader does not "helpfully"
swap it back to `postgres:16`).

## 4. The `.env` mistake

**Symptom:** The app half-works, then silently falls back to deterministic
analysis. Also: a committed `.env` would leak keys.

**Root cause:** `config.py` reads from a `.env` at repo root via
`env_file=".env"`. If you follow the README's key list but miss one variable
(e.g. the generic `LLM_*` pair), the real backend is never used and nothing
tells you.

**Fix:** `DEVELOPER_GUIDE.md` explains the *order of precedence* (Copilot →
custom endpoint → OpenAI) and states that the app is fully functional without
an LLM key — by design. That expectation-setting is the fix; the missing-key
silence is now a documented behavior, not a surprise.

## 5. Two frontends, one name

**Symptom:** After working in `frontend/`, you find a *second* app in
`superdocs-portfolio/` (a Next.js case-study site) and spend time wondering
which is "the" frontend.

**Root cause:** The repo intentionally ships two products: the working React
app (`frontend/`) and the portfolio that presents it
(`superdocs-portfolio/`). Nothing names them distinctly at the root.

**Fix:** The root README now has a top-of-file map: "The app (this repo) —
`frontend/`. The case-study portfolio — `superdocs-portfolio/`."

## 6. Extraction of a 2.7 MB PDF is not instant

**Symptom:** Uploading a large PDF appears to hang; the UI just spins.

**Root cause:** Text extraction from a large/scan-rich PDF is genuinely
slow, and there was no progress signal between "uploaded" and "extracted".

**Fix:** `DEVELOPER_GUIDE.md` documents realistic expectations (large PDFs are
slow; smaller text files are near-instant) and points to the run detail for
per-stage timing. The guide is explicit instead of the UI inventing optimism.

---

## What the guide changed because of this log

- Added a page-1 orientation and band legend.
- Added an MCP smoke-test procedure.
- Named the pgvector image requirement.
- Named the two-frontend split at the root.
- Set expectations for extraction time and silent LLM fallback.

Five real problems, each with a root cause, not a workaround — and each one
now has a concrete pointer in `DEVELOPER_GUIDE.md`.
