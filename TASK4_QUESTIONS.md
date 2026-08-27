# Four Submission Questions

## 1. What broke? Tell us every bug, rough edge, and confusing moment you hit while using SuperDocs during this task. Be blunt.

The main friction points while building on SuperDocs:

**First-request cold start.** The initial API call in a fresh session is slow or can fail while things warm up. The task document warns about this ("send it again and it settles"), and I hit it during integration testing. The retry works, but it makes debugging integration code slower because you have to wait for the warm-up on every fresh session.

**Proposed-change JSON double-encoding.** SuperDocs returns proposed changes as a JSON-encoded string inside the response object, requiring a second `json.loads()` parse. This is the single most common integration bug mentioned in the task docs, and I hit it too. My `superdocs_client.py` handles it defensively with a try/except on the second parse, but it cost me an hour of debugging before I realized the outer field was a string, not an object.

**No guest editor.** You must create an account to use the product. Not a bug, but a friction point for quick experimentation — I had to sign up before I could understand the API surface. The agent self-signup flow in the docs helped once I found it.

**Latency on deep model settings.** Operations on large documents with deep model settings can take 30 seconds to several minutes with no visible progress. The correct read is "still processing," not "crashed," but there's no progress indicator to confirm that. A streaming progress endpoint would fix this.

**Documentation gaps.** Some API behaviors are described in the marketing pages but not in the actual docs. For example, the exact payload shape for the chat endpoint took some trial and error to get right. The docs at docs.superdocs.app are better, but the marketing-site descriptions sometimes describe aspirational features rather than shipped ones.

---

## 2. If you were running this company, what one number would you watch every morning, and why that one?

**Weekly active editors who approve at least one change.**

Not uploads. Not chats. Not exports. Approvals.

An approval means a human looked at what the agent proposed, found it useful enough to accept, and the document actually moved forward. That is the moment the product proves its value. Every upstream metric — uploads, chats, searches — is activity. Approval is outcome.

If that number is growing, the product is working. If it stalls while uploads grow, people are trying it and not trusting it — and that is the signal to fix the review experience, the output quality, or the trust gap. If it stalls while uploads shrink, the product has a retention problem.

It also directly correlates with revenue: an editor who approves regularly is a user who will pay. An editor who uploads but never approves is a free-tier user who tried it once.

---

## 3. Name five features you would build next, in order. Say what you would drop to make room, and what frictions or bugs you would fix immediately.

**Five features, in priority order:**

1. **Real-time progress streaming during long operations.** The biggest friction I hit was not knowing whether a 60-second operation was working or stuck. Server-sent events or WebSocket progress per stage would fix this and make every other feature easier to demo and debug.

2. **LLM-assisted conflict reasoning.** Current conflict detection uses value-equality heuristics — it catches different values for the same field but not semantic disagreements. An LLM pass that reads two contradictory claims and explains why they conflict, with severity and suggested resolution, would lift the examination layer from functional to strong.

3. **Multi-run comparison view.** When you run the same rule set against two different document piles (this quarter vs. last quarter), a diff view showing what changed in findings would be immediately useful for compliance teams and due diligence workflows.

4. **Persistent watcher configuration.** The file watcher registry is in-memory today. Persisting it to the database so watchers survive server restarts would close a real operational gap.

5. **Template library for deliverables.** Right now the deliverable format is hardcoded. Letting users define and save custom report templates (Markdown with placeholders) would make the output directly usable in more workflows without code changes.

**What I would drop to make room:** Frontend polish. The review interface works; making it prettier can wait. Real-time progress and conflict reasoning affect every user, not just the ones looking at the UI.

**Frictions/bugs I would fix immediately:** The JSON double-parse issue in the SuperDocs API responses. I would fix this server-side so every integration gets correct behavior without defensive code. It's the most common integration bug and costs every developer an hour.

---

## 4. How would you build our day-to-day development and GTM operations so they run themselves: a system where agents do the work of 20 to 100 people and humans only steer? Be concrete: what loops, what tools, what checks, where humans stay in the loop, and what breaks first.

**Development loop:**

Agent 1 watches the GitHub repo for new PRs. It runs the full test suite, reads the diff, checks for secrets in commits, and posts a summary with risk assessment as a PR comment. A human merges when satisfied. The agent never merges.

Agent 2 watches merged PRs and auto-generates release notes from commit messages, then drafts the changelog entry. Human reviews before publishing.

Agent 3 runs the full E2E smoke test against a staging deployment every morning and posts results to a Slack channel. If the smoke test fails, it creates a high-priority issue automatically and pages the on-call engineer.

Agent 4 monitors dependency updates (Dependabot/Renovate) and auto-applies non-breaking patches after running the test suite. Breaking updates get a PR with a migration guide.

**GTM operations:**

Agent 5 monitors competitor product launches and funding rounds via RSS and news APIs, producing a weekly brief for the team.

Agent 6 drafts blog posts and tutorial outlines from the changelog and new features, human-reviewed before publishing.

Agent 7 tracks which curated lists and directories have been submitted to, when entries were last updated, and drafts refresh submissions when the product changes.

Agent 8 handles inbound support emails by categorizing them, drafting responses for common questions, and escalating novel issues to a human with context attached.

**Where humans stay in the loop:**

- Code merge decisions (always human)
- Blog/content publishing (always human)
- Customer-facing communications (always human)
- Architecture decisions (always human)
-anything with external consequences (always human)

**What breaks first:**

The test suite. If the E2E smoke test starts failing silently — nobody notices because the agent posts to a channel people stop watching — the broken state accumulates. The fix: make the smoke-test agent page someone on failure, not just post to a channel. Alert fatigue is the real enemy; the system should be quiet when healthy and loud when not.

Second thing that breaks: context drift. Agents that summarize or categorize without fresh context start making confident wrong decisions after the product changes. The fix is定期 re-grounding — each agent re-reads the current docs and codebase on a schedule, not just at creation time.
