---
name: slop-audit
description: >-
  Run the mandatory Cooldown diff-scoped audit for agentic slop, duplication,
  god-file growth, performance regressions, test quality, and doc drift.
---

# Slop Audit (Cooldown Gate)

Run this in a fresh chat at the end of every build cycle. Stay **read-only**
against source code—report findings first so fixes land in clean, scoped PRs.

## Steps

1. **Determine scope.** Find the cycle base SHA from `.plans/cycle-current.md`
   (or ask the user for the range, e.g. `<base>..dev`). Run:
   `git diff --stat <base>..HEAD`
   Focus on changed files and the boundaries they touch—do not scan untouched
   parts of the codebase.
2. **Run mechanical checks first** (whichever exist in the repo):
   - `python3 scripts/spec.py lint`
   - `python3 scripts/loc_ratchet.py` (if configured)
   - Project linters / dead-code tools (`ruff`, `biome`, `knip`, `vulture`)
3. **Audit the cycle diff against the 6 Agentic Slop Checks:**
   - **Duplication & Shims:** Copy-pasted routes/views/helpers (>30 lines),
     pass-through wrappers, dead feature flags, stale refactor comments.
   - **Architecture & Deep Modules:** Route-to-route imports, leaking backend
     imports, god-file growth, or complex shallow wrappers that should be one
     clean module.
   - **Performance Hot Paths:** Queries inside loops (N+1), per-card/per-request
     DB or SSE connections, unpaginated lists/DOM popovers, unbounded prompts or
     queues, blocking sync I/O on async event loops.
   - **Test Quality:** Tautological assertions (`in (200, 404)`, `>= 0`),
     source-regex checks instead of behavior tests, heavy DB wipes on pure unit
     tests, or notable suite slowdown.
   - **Security Delta:** Any new/changed route, upload, outbound fetch, auth
     check, or AI budget path missing validation, transactions, or rate limits.
   - **Docs & Config Sync:** Drift in `docs/api/`, `docs/specs/`, OpenAPI,
     `.env.example`, `docker-compose*.yml`, or `docs/README.md` / `docs/CHANGELOG.md`.
4. **Write `.plans/audits/YYYY-MM-DD-cycle-audit.md`** in plain language:
   - Ranked table (`Critical / High / Medium / Low`) with exact `file:line`.
   - Separate **Fix now (Cooldown PR)** vs **Defer to `docs/backlog.md`**.
   - Ready-to-paste `B-NNN [debt]` lines for deferred items.
5. **Exit cleanly.** Print a fresh-chat prompt to implement the Cooldown cleanup
   PR or run `retro`.
