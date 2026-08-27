# Task 4 — Submission Checklist

## Deliverables (in this repository)

- [x] One-page write-up (`TASK4_WRITEUP.md`)
- [x] Architecture diagram (`TASK4_ARCHITECTURE.svg`)
- [x] Four submission questions (`TASK4_QUESTIONS.md`)
- [x] Demo recording script (`TASK4_DEMO_SCRIPT.md`)
- [x] This checklist (`TASK4_CHECKLIST.md`)

## Manual Actions (you must do these)

- [ ] **Record demo video** (3-5 min) using `TASK4_DEMO_SCRIPT.md` as guide
- [ ] **Upload video to YouTube** (public or unlisted)
- [ ] **Put video copy in Google Drive** and share link
- [ ] **Put write-up and diagram in Google Drive** alongside video
- [ ] **Rename GitHub repo** to `doctask-<your-name>` (not "SuperDocs")
- [ ] **Invite `o-kadam` as collaborator** on the private repo
- [ ] **Fork `superdocsapp/superdocs-builds`** and open PRs for Task 2 builds:
  - [ ] PR: SOP training packet into `use-cases/` folder
  - [ ] PR: Report writer skill into `use-cases/` folder
- [ ] **Fill submission form** when received (links, GitHub handle, answers, etc.)

## Verification Already Complete

- [x] 155/155 tests pass without live API keys
- [x] Backend E2E smoke test passed over HTTP
- [x] Frontend builds cleanly (Vite, 24 modules, 0 errors)
- [x] No-findings regression test exists and passes
- [x] All 10 use cases documented with named buyers
- [x] All 5 floor behaviors tested
- [x] All 5 differentiators tested (D10 partial — stage timings always, token/cost requires key)
- [x] Both Task 2 builds code-complete with tests
- [x] README updated with architecture, MCP, endpoints

## Remaining Technical Blockers

| Blocker | Severity | Who Resolves |
|---|---|---|
| Live SuperDocs API verification (A3) | MEDIUM | Needs your API key |
| Token/cost fields on Run model never populated | LOW | Orchestrator integration needed |
| Conflict detection is heuristic, not LLM | LOW | Future work — documented |

## Repo Mechanics

| Item | Status |
|---|---|
| Private repo on GitHub | [ ] Not yet renamed |
| `o-kadam` invited | [ ] Not yet invited |
| PRs to `superdocsapp/superdocs-builds` | [ ] Not yet opened |
| `superdocs-portfolio/` | ✅ Frozen — not modified |
