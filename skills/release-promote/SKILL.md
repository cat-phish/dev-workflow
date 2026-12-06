---
name: release-promote
description: >-
  Manage dev-to-testing QA checklist updates and safe testing-to-main release
  cuts with date or semver tags and docs/CHANGELOG.md updates.
---

# Release Promote

Manages the `dev -> testing -> main` promotion pipeline safely without
cherry-picking features out of order.

## Mode 1 — Promote `dev` to `testing`
1. **Run full checks on `dev`** (all tests, builds, linters, `spec.py lint`).
   Never push `testing` on a red suite.
2. **Inspect range:** Run `git log --oneline testing..dev`.
3. **Update `docs/testing-checklist.md`** (skip only if no app code or runtime
   deps changed):
   - Append a section headed with today's date and `dev` commit range.
   - Add one `- [ ]` item per user-visible change written as plain instructions
     ("where to go, what to do, what should happen"), ending with
     `(<sha>, YYYY-MM-DD)` or `(<first>..<last>, YYYY-MM-DD)`, oldest first.
4. **Update `docs/CHANGELOG.md`** (agent draft only; **never edit root
   `CHANGELOG.md`**).
5. Commit checklist/changelog on `dev`, then show the user the exact push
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
   `docs/testing-checklist.md`.
