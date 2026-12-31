---
name: cycle-plan
description: >-
  Triage BACKLOG.md and approved specs into a Shape Up build cycle of
  vertical PRs, written to a resumable .plans/cycle-current.md playbook.
---

# Cycle Plan

Use this skill **only when the user explicitly asks** to plan or start a Shape
Up build cycle (3–8 small, vertical PRs off `dev`). Do **not** create
`.plans/cycle-current.md` unprompted after a daily-brief follow-up, Cooldown
cleanup, retro follow-up, or localized fix—route those to `quick-fix`, or leave
deferred items in the backlog until the user asks for a new cycle.

## Steps

1. **Gather inputs.** Run `python3 scripts/spec.py list --status Approved` and
   skim `BACKLOG.md` (`[high]` entries first) + `docs/roadmap.md`. Confirm the cycle goal, appetite
   (typically 1–2 weeks), and any unapproved specs that must wait.
2. **Slice vertically ("tracer bullets").** Break each feature into thin
   end-to-end PRs that leave `dev` working and tested after every merge. Avoid
   giant horizontal "all backend first, all frontend later" PRs.
   - **New project:** if the repo has no app code yet (only workflow docs and
     scripts), PR 1 is a **walking skeleton**. It adds the framework scaffold
     that starts and serves one trivial page or command, plus one smoke test.
     It also turns the planned build/lint/test commands in `AGENTS.md` into
     real ones, gets pre-commit passing, and marks the dependency ledger in
     `docs/roadmap.md` approved. Feature PRs start at PR 2, and a quick-fix PR
     (Step 3) moves after the skeleton.
3. **Slot parked quick fixes.** List the open `Quick fix:` entries in
   `BACKLOG.md` (`[high]` first) and ask which ones join this cycle.
   - A fix that touches files a feature PR already changes goes into that PR's
     checklist.
   - The rest go together into **PR 1 — Quick fixes (B-NNN, ...)**, so they
     land before feature work. Use `Spec: none (backlog B-NNN, ...)`, the
     `wf models standard` hint, and one checklist line per entry: failing
     test, fix, move the entry to **Done** (`-> fixed YYYY-MM-DD`).
   - Keep that PR to about 5 fixes. Leave the rest in the backlog; `next`
     keeps listing them.
4. **Write `.plans/cycle-current.md`** using this resumable structure per PR:
   - `### PR <N> — <Title>`
   - `- **Status:** todo | in-progress | paused | done`
   - `- **Branch:** <type>/<slug>` (branched off `dev`)
   - `- **Spec:** <ID> (behaviors: ...)`
   - `- **Model hint & /plan:** <wf models output> | Yes/No` (see the guide below)
   - `- **Files:** <exact paths>`
   - `- **Checklist:**` small `- [ ]` steps. The last PR of each feature has one
     for its paragraph in `docs/README.md`.
   - `- **Verify:**` exact targeted test/build command
   - `- **Resume:**` blank until work pauses (branch, last green check, next step)
5. **Include a cycle header** recording the starting `dev` commit SHA
   (`Cycle base SHA: <sha>`) so Cooldown `slop-audit` can diff the exact cycle.
   Note that each `PR <N>` item is a local scoped slice merged into `dev`, not
   a separate GitHub Pull Request.
6. **Exit cleanly.** Save PR 1 to `.plans/next.md` (per the `next` skill
   format) and print PR 1's `Model hint & /plan` line right above a
   harness-neutral copy-pasteable fresh-chat prompt (no `/<skill>` or `$<skill>`
   prefix):
   ```text
   Next chat: <wf models output> | /plan: Yes/No
   [/plan ]Use the pr-implement skill on PR 1 (<Title>) from .plans/cycle-current.md. Expected: <wf models output> | Plan mode: Yes/No
   ```

## Model & Reasoning Guide

Choose a tier by risk and scope, including the work needed to verify the PR.
Copy the full output of `wf models <tier>` into the PR's model hint.

| Tier | Work | `/plan` |
|---|---|---|
| Deep | Ambiguous cross-service bugs, transaction/concurrency/migration/journal/undo or permission changes, multi-process or restart-state verification, cross-layer PRs spanning 3+ subsystems (~12+ files), risky refactors | Yes when the approach needs review before edits |
| Standard | Scoped single-subsystem API or UI features, scoped bug fixes, straightforward integrations, or `release-promote` | No by default |
| Light | Dead-code removal, test deduplication, mechanical edits, or doc sync with a known check | No by default |
