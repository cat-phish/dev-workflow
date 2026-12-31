---
name: slop-audit
description: >-
  Run the mandatory Cooldown diff-scoped audit for agentic slop, duplication,
  god-file growth, performance regressions, test quality, and doc drift.
---

# Slop Audit (Cooldown Gate)

Run this **once** in a fresh chat at the end of a build cycle. Stay **read-only**
against source code—report findings first so fixes land cleanly. Cooldown is a
single pass: Cooldown cleanup fixes use `quick-fix` and must **never** create a
new `.plans/cycle-current.md`, a new feature spec, or a second `slop-audit`.
For the audit, prefer a Deep-tier model from a different family than the model
that implemented most of the cycle.

## Steps

1. **Determine scope.** Find the cycle base SHA from `.plans/cycle-current.md`
   (or ask the user for the range, e.g. `<base>..dev`). Run:
   `git diff --stat <base>..HEAD`
   Focus on changed files and the boundaries they touch—do not scan untouched
   parts of the codebase. Search the open entries in `BACKLOG.md` for those
   files: a finding that is already logged names its `B-NNN` in the report
   instead of getting a new entry.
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
     Calibrate severity against the project's actual runtime and deployment
     boundary—do not rank theoretical edge cases on unsupported/uninstalled
     versions or unreachable paths as `High` / `Fix now`; defer them as `Low`.
   - Separate **Fix now (Cooldown PR)** vs **Defer to backlog** (`BACKLOG.md`
     or the backlog path in `.workflow.toml`).
   - Ready-to-paste backlog lines for deferred items so they are not lost when
     `.plans/` is cleaned up. Use the format `scripts/spec.py lint` accepts
     under `## Tech debt` (no `- [ ]` checkboxes), numbering from the highest
     existing `B-NNN` in the backlog. Say these IDs are provisional: whoever
     copies the lines renumbers them from the backlog's highest `B-NNN` at copy
     time, because other work may add entries in between:
     `- B-012 [debt] [low] (YYYY-MM-DD, from slop-audit) Summary with file:line`
     (priority `[low]` for `Low` findings, otherwise `[medium]`)
5. **Exit cleanly.** Save `.plans/next.md` and print a fresh-chat `Next chat:`
   prompt with the full output of `wf models standard` and `/plan: No` for
   either follow-up:
   - If there are `Fix now` items: use `quick-fix` to land the single Cooldown
     cleanup PR and copy deferred items into the backlog, then proceed straight
     to `retro` (do not run a second `slop-audit`).
   - If there are no `Fix now` items: proceed straight to `retro`.
