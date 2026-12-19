---
name: quick-fix
description: >-
  Fast-track lane for small daily-use bugs or UX annoyances without full cycle
  or spec ceremony: reproduce with a failing test first, apply a minimal fix,
  and verify.
---

# Quick Fix

Use this skill for localized bugs, Cooldown cleanup PRs, or small follow-ups
(< 1 hour, 1–3 code files). Small targeted edits to an existing spec, ADR, or
threshold (such as tightening a validation rule or minimum version) stay in
`quick-fix`—update the existing spec/ADR in the same commit instead of creating
a new spec or cycle plan. Switch to `spec-author` only for genuinely new
features or multi-file redesigns.

## Steps

1. **Start clean on `dev`.** Commit straight to `dev` for trivial 1-commit
   fixes, or create a short-lived local branch `fix/<short-slug>` off `dev` if
   the fix may take several iterations.
2. **Diagnose before editing.** Locate the root cause by reading only the
   relevant code paths. Explain the root cause in 2–3 sentences before changing
   code.
3. **Reproduce with a failing test.** Add the smallest test that reproduces the
   bug and confirm it fails before your fix (note why if a UI/manual check is
   the only feasible repro).
4. **Apply the minimal fix.** Keep the diff tight (follow the `ponytail`
   skill—grep all callers, fix root cause once, smallest complete diff—on
   harnesses without Ponytail hooks). Do not refactor unrelated code; log side
   discoveries in `BACKLOG.md`.
5. **Verify.** Run targeted tests, typecheck, and linter. Confirm the new test
   passes.
6. **Docs & commit.** Update `docs/CHANGELOG.md` if user-facing (never edit
   root `README.md` or `CHANGELOG.md`). If the user wants this on `testing`
   immediately, add one unticked QA item to `docs/testing-checklist.md`. If the
   fix came from a backlog entry, move that entry to **Done** with
   `-> fixed YYYY-MM-DD` in the same commit. Commit cleanly (user identity only). If you used a local branch, merge it locally
   back into `dev` and delete the branch once green—do not open a GitHub PR.
   Do **not** create `.plans/cycle-current.md` or schedule a `slop-audit` after
   a `quick-fix` (for a Cooldown cleanup PR, update `.plans/next.md` and print
   a `Next chat:` prompt for `retro` with `wf models standard` and `/plan: No`).
