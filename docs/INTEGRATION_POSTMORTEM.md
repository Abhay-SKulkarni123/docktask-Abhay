# Integration Postmortem — SuperDocs

An honest account of what went wrong while integrating **SuperDocs** itself
(the Doc Intelligence platform) and then **building on it** (Task 2 builds, the
MCP skills, the SOP packet). This is an engineer talking to the next engineer —
specific, unflattering where it should be, every problem with a root cause
rather than a workaround. The same log is delivered to the team as a product
report.

The five problems below are the ones that genuinely cost the most time or
created the most misdirection. Each gets: the symptom, the root cause, and the
fix.

---

## Problem 1 — The dependency was right in the README and still wrong on disk

**Symptom:** After `pip install -r requirements.txt`, `uvicorn backend.app.main:app`
crashed with `ModuleNotFoundError: No module named 'pgvector'`, even though the
vector-store feature worked earlier in the same day.

**Root cause:** Two environments existed. The virtualenv `.venv` had been
created before the `pgvector` dependency was added to `requirements.txt`, so a
later `pip install` into a *system* interpreter masked the missing package in
the venv. The README said "install requirements" but never said "re-run it after
a requirements change".

**Fix:** Document that the venv must be (re)installed from `requirements.txt`
whenever it changes; the developer guide now states this explicitly. The real
fix was re-running the install against the correct interpreter.

## Problem 2 — MCP failures were invisible

**Symptom:** The MCP server exited silently; a client reported "no such tool"
with no usable server trace. Debugging the protocol itself took most of an
afternoon.

**Root cause:** MCP over stdio has no human-visible binding until a client sends
a request, and an exception in the server is written to the subprocess's stderr,
which the client owns. The developer had no way to see it.

**Fix:** A standalone smoke test that speaks the raw protocol
(§8 of `docs/DEVELOPER_GUIDE.md`) isolates the server from the client. **Product
signal for the team:** an `mcp --selfcheck` flag that runs `initialize` +
`tools/list` would have saved that afternoon.

## Problem 3 — "PostgreSQL 16" was not PostgreSQL 16 + pgvector

**Symptom:** Docker Postgres came up green; every vector operation failed
("type vector does not exist").

**Root cause:** Vector search depends on `pgvector`, which the stock `postgres`
image does not bundle. Naming the image "PostgreSQL 16" in the README was true
and yet insufficient — the requirement is the *image*, not the version number.

**Fix:** Pin `pgvector/pgvector:pg16` in `docker-compose.yml` and say so in the
guide. **Product signal:** the platform's docs should call this out as a
first-class setup step, not leave it to the compose file to imply.

## Problem 4 — The "one API client for everything" assumption

**Symptom:** The SuperDocs four-call client, the SOP exporter, and the two MCP
skills each re-discovered the same upload/chat/approve/export shape independently,
drifting on error handling (one parsed `changes` as JSON, one expected a list).

**Root cause:** No single shared client was treated as canonical at first; each
feature "wrapped" the API its own way. Drift is the predictable cost of that.

**Fix:** Centralize on `backend/app/services/superdocs_client.py` as the single
contract implementation and route both skills through it. This is now the rule
the developer guide documents. **Product signal:** a lightweight client SDK
would remove this class of bug for every future builder.

## Problem 5 — Most-parallel move was also the least observable

**Symptom:** Splitting work across many parallel tracks (backend service, two
MCP skills, template pack content, portfolio) produced overlap: two files got
written that competed for one MCP server name before a single source of truth
was chosen.

**Root cause:** The large surface of "build on SuperDocs" meant many entry
points, and without a written index of *which file owns what*, parallel tracks
collided. The task list says several people may build the same thing and all
count — but within one repo that same generosity causes merge friction.

**Fix:** The repo now has a written map (README + `docs/DEVELOPER_GUIDE.md`
"Where the built-on-SuperDocs pieces live") that names the owner file for each
capability before new work starts.

---

## What the team could ship from these findings

1. An `--selfcheck` mode on the MCP server (Problem 2).
2. A first-class "pgvector" setup doc, not an implied one (Problem 3).
3. A public SuperDocs client SDK as the single source of truth (Problem 4).
4. A "who owns this capability" index enforced by merge review (Problem 5).

Every problem above has a root cause, not a workaround. If any of these read as
a complaint about the product, they are not meant to — three of the five are
about *our own* integration discipline, and the product's honest-contract design
is precisely what made the fixes small.
