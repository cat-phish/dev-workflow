---
name: release-promote
description: >-
  Close a cycle by promoting dev to testing (local smoke test and QA
  checklist), or, only when the user asks, release to main (with or without a
  testing branch) or ship an urgent hotfix straight to main.
---

# Release Promote

Manages release promotion safely without cherry-picking features out of order.

## When a Cycle Ends

With a testing branch, **Mode 1 closes the cycle**. Testing on that branch is
long-term and spans many cycles: unticked checklist items never block closing a
cycle or starting the next one.

**Mode 2 runs only when the user asks to release to `main`.** Never suggest it,
save it in `.plans/next.md`, or print it as a `Next chat:` step. The same
applies to **Hotfix to `main`**.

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

## Versioning & Release Notes

Read any optional versioning keys under `[release]` in `.workflow.toml`:

- `versioning`: `"semver"` (`vMAJOR.MINOR.PATCH`) or `"date"` (`YYYY.MM.DD`). If
  absent, follow the repo's existing tag convention.
- `version_file`: path to the file holding the app version (for example
  `package.json`; keep its lockfile root version in step when present).
- `release_notes`: path to an in-app What's new / release-notes file (for
  example `shared/src/whatsNew.ts`), newest entry first. Never write or commit
  entries without the user's approval.
- `bump_on_testing`: when `true` (for repos where `testing` is a live server
  that gets multiple pushes before `main`):
  - **Mode 1 (`dev -> testing`):** on pushes with user-visible changes, bump
    `version_file` (minor for features, patch for fixes worth announcing; small
    follow-up fixes to something already on `testing` may skip a bump) and
    draft one new entry in `release_notes` covering changes since the previous
    entry. Show the draft and wait for the user to edit and approve it before
    committing on `dev`. Never remove or consolidate earlier entries.
  - **Mode 2 (`testing -> main`):** tag the merge commit with the version
    already in `version_file` at that commit (`v<version>`). `main` may skip
    intermediate version numbers when multiple `testing` pushes merge together,
    and all intermediate `release_notes` entries stay intact so nothing is lost.
- When `bump_on_testing` is absent or `false`, bump `version_file` and draft
  `release_notes` (if configured) for user approval at Mode 2 or Mode 3 instead.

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
6. **Version & release notes (if `[release].bump_on_testing = true`):** when
   this push has user-visible changes, follow **Versioning & Release Notes**
   above (bump `version_file`, show the draft entry for `release_notes`, and
   wait for user approval before committing). Re-run affected checks/builds if
   code or `package.json` changed.
7. Commit checklist/changelog (and any approved version/notes update) on `dev`,
   clear `.plans/next.md` (and any stale `.plans/handoff.md`) if present, then
   show the user the exact push command
   (`git push origin dev && git push origin dev:testing`) or run it if asked.
   The cycle is now closed: do not add a follow-up step for testing or for
   releasing to `main`.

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
   what ships untested), and proposed tag (`v<version>` from `version_file` at
   that commit when `bump_on_testing = true`; otherwise `vX.Y.Z` or
   `YYYY.MM.DD` per repo convention, bumping `version_file` and drafting
   `release_notes` for approval if configured). Create the release branch/PR if
   asked, and after merge prune the shipped items from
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
   `CHANGELOG.md`**) if not already current, plus `version_file` and approved
   `release_notes` if configured under `[release]`.
4. **Promote to `main`:** Show the commit range, proposed tag (if the repo uses
   tags), and exact merge/push commands—or merge `dev` into `main` locally if
   asked. Skip `docs/testing-checklist.md`, and remove `.plans/next.md` (and
   any stale `.plans/handoff.md`) once promotion finishes.

## Hotfix to `main` (only when asked)

A one-off fix for an urgent bug on `main` that cannot wait for the next
release. It works with any manual test target and changes nothing about how
the repo is set up: `dev`, `testing`, and the checklist carry on as before.

1. **Branch from `main`:** `git switch -c hotfix/<slug> main`.
2. **Fix like `quick-fix`:** reproduce with a failing test, apply the smallest
   fix, and run full checks (all tests, builds, linters) on the branch. Fix only
   the reported bug; anything else goes to `BACKLOG.md`. If the repo stores its
   version in a file (for example `package.json`), bump the patch version in
   the same branch.
3. **Brief local check:** give the user 1–3 steps to confirm the fix on the
   hotfix branch and **pause for their OK** unless they say they already tested.
4. **Merge into `main`:** show the commands, or run them if asked:
   `git switch main && git merge --no-ff hotfix/<slug>`, then tag the next patch
   version (`vX.Y.Z` -> `vX.Y.(Z+1)`) or today's `YYYY.MM.DD` date, per repo
   convention. Show the push command (`git push origin main <tag>`); run it
   only if asked.
5. **Merge `main` back into `dev`:** `git switch dev && git merge main`. If
   `dev` has changed the same code, keep `dev`'s version with the fix applied,
   and make sure the new regression test passes on `dev`. Run full checks.
   With a testing branch, the fix reaches `testing` at the next Mode 1.
6. **Docs on `dev`:** add a `docs/CHANGELOG.md` entry (agent draft only; never
   edit root `CHANGELOG.md`). With a testing branch, add one `- [ ]` item to the
   "already on `main`" section of `docs/testing-checklist.md`, ending with
   `(hotfix <sha>, YYYY-MM-DD)`, so the user can confirm the fix in production.
   If the bug came from a backlog entry, move it to **Done** with
   `-> fixed YYYY-MM-DD`. Commit on `dev`.
7. **Clean up:** delete `hotfix/<slug>`, and remove `.plans/next.md` (and any
   stale `.plans/handoff.md`) if this hotfix wrote one.
