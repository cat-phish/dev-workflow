---
name: quick-fix
description: >-
  Fast-track lane for small daily-use bugs or UX annoyances without full cycle
  or spec ceremony: reproduce with a failing test first, apply a minimal fix,
  and verify.
---

# Quick Fix

Use this skill for localized bugs or annoyances noticed while using the app
(< 1 hour, 1–3 files). If the fix changes a documented `BEHAVIOR-ID` or expands
into a multi-file redesign, stop and switch to `spec-author` instead.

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
   discoveries in `docs/backlog.md`.
5. **Verify.** Run targeted tests, typecheck, and linter. Confirm the new test
   passes.
6. **Docs & commit.** Update `docs/CHANGELOG.md` if user-facing (never edit
   root `README.md` or `CHANGELOG.md`). If the user wants this on `testing`
   immediately, add one unticked QA item to `docs/testing-checklist.md`. Commit
   cleanly (user identity only). If you used a local branch, merge it locally
   back into `dev` and delete the branch once green—do not open a GitHub PR.
