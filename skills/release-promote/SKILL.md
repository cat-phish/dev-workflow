---
name: release-promote
description: >-
  Close a cycle by promoting dev to testing (local smoke test and QA
  checklist), or, only when the user asks, release to main (with or without a
  testing branch).
---

# Release Promote

Manages release promotion safely without cherry-picking features out of order.

## When a Cycle Ends

With a testing branch, **Mode 1 closes the cycle**. Testing on that branch is
long-term and spans many cycles: unticked checklist items never block closing a
cycle or starting the next one.

**Mode 2 runs only when the user asks to release to `main`.** Never suggest it,
save it in `.plans/next.md`, or print it as a `Next chat:` step.

## Resolve the Repo's Manual Test Target

Read `[release].manual_test_target` in the repo's `.workflow.toml` before
choosing a branch range or preparing a release prompt.

- `local-dev` uses **Mode 3**. Run the `dev` checkout on the machine that
  hosts the app and smoke-test that instance before promoting `dev` to `main`.
  This setting takes precedence over existing local and remote `testing` refs.
- `testing-branch` uses **Modes 1 and 2**. Do the brief local smoke test first,
  then use the environment running `testing` for release QA.
- If the setting is absent, check `refs/heads/testing` and
  `refs/remotes/origin/testing` with `git show-ref --verify`. Use Modes 1 and 2
  if either ref exists. Otherwise use Mode 3.

## Checklist Markers

Items in `docs/testing-checklist.md` use four markers:

- `- [ ]` not tested yet. Blocks the merge point.
- `- [x]` passed.
- `- [~]` waived: the user chose not to test it, for example because the setup
  is too costly. Write the reason at the end: `— waived: <reason>`. Counts as
  ticked for the merge point. Only the user waives an item; never waive one on
  your own.
- `- [!]` failed. Write what happened and the backlog id at the end:
  `— failed: <what happened> (B-NNN)`. Blocks the merge point like `- [ ]`.
  When the user reports a failure, mark the item, add a `[bug]` backlog entry,
  and fix it with `quick-fix`.

When the fix for a `- [!]` item reaches `testing`, change it back to `- [ ]`,
keep the failure note, and extend its trailing reference to end at the fix
commit: `(<first>..<fix sha>, YYYY-MM-DD)`. Do not add a separate item. The
longer range keeps Mode 2 from releasing the feature without its fix.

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
   asked. The cycle is now closed: do not add a follow-up step for testing or
   for releasing to `main`.

## Mode 2 — Promote `testing` to `main` (only when asked)
1. **Find safe merge point:** Read `docs/testing-checklist.md` (excluding any
   "already on `main`" section). Locate the **oldest blocking item**: the
   oldest `- [ ]` or `- [!]` item. `- [x]` and `- [~]` items do not block.
   - The merge point is the commit immediately before that item's first commit.
   - If that commit lands inside a ticked or waived item's range, step back to
     just before that item's first commit so no feature merges halfway.
   - Never cherry-pick across blocking items.
2. **Verify and show release steps:** Show the exact commit SHA, included items
   (list waived `- [~]` items separately with their reasons, so the user sees
   what ships untested), and proposed tag (`vX.Y.Z` or `YYYY.MM.DD` per repo
   convention), create the release branch/PR if asked, and after merge prune the shipped items from
   `docs/testing-checklist.md` and remove `.plans/next.md` (and any stale
   `.plans/handoff.md`) if present.

## Mode 3 — Test `dev` locally and promote directly to `main`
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
