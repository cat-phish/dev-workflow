---
name: release-promote
description: >-
  Manage end-of-cycle local manual smoke tests, dev-to-testing QA checklist
  updates, and safe releases to main (with or without a testing branch).
---

# Release Promote

Manages release promotion safely without cherry-picking features out of order.

## Detect Branch Pipeline First
Check whether the repo has a `testing` branch (`git show-ref --verify refs/heads/testing` or `refs/remotes/origin/testing`):
- **Has `testing` branch:** Use **Mode 1 (`dev -> testing`)** and **Mode 2 (`testing -> main`)**.
- **No `testing` branch** (local / single-VM apps tested directly on this machine): Use **Mode 3 (Direct `dev -> main`)**.

## Mode 1 — Promote `dev` to `testing`
1. **Run full checks on `dev`** (all tests, builds, linters, `spec.py lint`).
   Never push `testing` on a red suite.
2. **Inspect range:** Run `git log --oneline testing..dev`.
3. **Brief local manual smoke test (before pushing):** Give the user a short
   3–5 item sanity check for the user-visible changes in `testing..dev`
   (how to start/restart locally, where to go, what should happen) and **pause
   for their OK** unless they say they already tested locally or want to skip.
   If they find an issue, fix it via `quick-fix` (no new cycle or `slop-audit`)
   before continuing.
4. **Update `docs/testing-checklist.md`** (skip only if no app code or runtime
   deps changed):
   - Append a section headed with today's date and `dev` commit range.
   - Add one `- [ ]` item per user-visible change written as plain instructions
     ("where to go, what to do, what should happen"), ending with
     `(<sha>, YYYY-MM-DD)` or `(<first>..<last>, YYYY-MM-DD)`, oldest first.
5. **Update `docs/CHANGELOG.md`** (agent draft only; **never edit root
   `CHANGELOG.md`**).
6. Commit checklist/changelog on `dev`, clear `.plans/next.md` (and any stale
   `.plans/handoff.md`) if present, then show the user the exact push
   command (`git push origin dev && git push origin dev:testing`) or run it if
   asked.

## Mode 2 — Promote `testing` to `main`
1. **Find safe merge point:** Read `docs/testing-checklist.md` (excluding any
   "already on `main`" section). Locate the **oldest unticked `- [ ]` item**.
   - The merge point is the commit immediately before that item's first commit.
   - If that commit lands inside a ticked item's range, step back to just before
     that ticked item's first commit so no feature merges halfway.
   - Never cherry-pick across unticked items.
2. **Verify and show release steps:** Show the exact commit SHA, included items,
   and proposed tag (`vX.Y.Z` or `YYYY.MM.DD` per repo convention), create the
   release branch/PR if asked, and after merge prune the shipped items from
   `docs/testing-checklist.md` and remove `.plans/next.md` (and any stale
   `.plans/handoff.md`) if present.

## Mode 3 — Direct `dev` to `main` (Repos Without `testing`)
1. **Run full checks on `dev`** (all tests, builds, linters, `spec.py lint`).
2. **Inspect range & brief local manual smoke test:** Run
   `git log --oneline main..dev`. Give the user a short 3–5 item manual check
   for the user-visible changes (including any local service restart, such as
   `systemctl --user restart <service>`) and **pause for their OK** unless they
   already tested locally. If they find a bug, fix it via `quick-fix` before
   merging.
3. **Update `docs/CHANGELOG.md`** (agent draft only; **never edit root
   `CHANGELOG.md`**) if not already current.
4. **Promote to `main`:** Show the commit range, proposed tag (if the repo uses
   tags), and exact merge/push commands—or merge `dev` into `main` locally if
   asked. Skip `docs/testing-checklist.md`, and remove `.plans/next.md` (and
   any stale `.plans/handoff.md`) once promotion finishes.
