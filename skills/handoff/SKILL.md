---
name: handoff
description: >-
  Checkpoint current task state to .plans/handoff.md with a copy-pasteable
  resume prompt before clearing context, hitting usage limits, or switching
  harnesses.
---

# Handoff

Use this skill before clearing a chat, when approaching a usage limit, or when
handing work to another harness (Claude, Codex, or Antigravity).

## Steps

1. **Inspect current state.** Run `git branch --show-current` and
   `git status --short`.
2. **Update active plan.** If `.plans/cycle-current.md` has an `in-progress`
   PR, tick completed items, set `Status: paused`, and fill in its `Resume:`
   line.
3. **Write `.plans/handoff.md`** (concise, under 60 lines):
   - **Date & Branch:** current date, branch, base commit.
   - **Goal:** 1–2 sentences on what is being built/fixed.
   - **Completed:** bullet list of verified changes and passing commands.
   - **In Progress / Remaining:** exact files, line numbers, and next concrete
     step (plus any failing test output summary).
   - **Gotchas:** any dead ends already ruled out so the next session does not
     repeat them.
   - **Recommended next chat:** model, reasoning effort, and `/plan` flag (copy
     from the active PR's `Model hint & /plan` line in `.plans/cycle-current.md`
     if present). If there is no saved hint, use `wf models <tier>` for the
     task the next chat will resume.
4. **Save `.plans/next.md` and print the next-chat handoff.** Write
   `.plans/next.md` (with `Read first: .plans/handoff.md` and the same model,
   `/plan`, skill, and prompt), then print the model/effort/`/plan` header
   right above a 1-line resume prompt the user can paste into a fresh chat (or
   resume with `Use the next skill`):
   ```text
   Next chat: <saved hint or wf models output> | /plan: Yes/No
   Resume from .plans/handoff.md (and .plans/cycle-current.md if present). Follow AGENTS.md.
   ```
