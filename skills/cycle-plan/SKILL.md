---
name: cycle-plan
description: >-
  Triage docs/backlog.md and approved specs into a Shape Up build cycle of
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
   skim `docs/backlog.md` + `docs/roadmap.md`. Confirm the cycle goal, appetite
   (typically 1–2 weeks), and any unapproved specs that must wait.
2. **Slice vertically ("tracer bullets").** Break each feature into thin
   end-to-end PRs that leave `dev` working and tested after every merge. Avoid
   giant horizontal "all backend first, all frontend later" PRs.
3. **Write `.plans/cycle-current.md`** using this resumable structure per PR:
   - `### PR <N> — <Title>`
   - `- **Status:** todo | in-progress | paused | done`
   - `- **Branch:** <type>/<slug>` (branched off `dev`)
   - `- **Spec:** <ID> (behaviors: ...)`
   - `- **Model hint & /plan:** <Model (Effort)> *(alt: ...)* | Yes/No` (pick from the routing guide below)
   - `- **Files:** <exact paths>`
   - `- **Checklist:**` small `- [ ]` steps
   - `- **Verify:**` exact targeted test/build command
   - `- **Resume:**` blank until work pauses (branch, last green check, next step)
4. **Include a cycle header** recording the starting `dev` commit SHA
   (`Cycle base SHA: <sha>`) so Cooldown `slop-audit` can diff the exact cycle.
   Note that each `PR <N>` item is a local scoped slice merged into `dev`, not
   a separate GitHub Pull Request.
5. **Exit cleanly.** Save PR 1 to `.plans/next.md` (per the `continue` skill
   format) and print PR 1's `Model hint & /plan` line right above a
   harness-neutral copy-pasteable fresh-chat prompt (no `/<skill>` or `$<skill>`
   prefix):
   ```text
   Next chat: <Model (Effort)> (alt: <Alt>) | /plan: Yes/No
   Use the pr-implement skill on PR 1 (<Title>) from .plans/cycle-current.md.
   ```

## Model & Reasoning Guide

Assign each PR a concrete model, reasoning effort, and `/plan` flag based on risk and scope:

| Work Type | Recommended Model & Effort | `/plan` | Examples |
|---|---|---|---|
| **Hard / risky PR** | **Opus (High)** *(alt: Gemini Carbon High for heavy backend/SQL/async)* | **Yes** | Concurrency, transactions, security boundaries, multi-file refactors |
| **Normal vertical PR** | **Sonnet (High)** *(alt: Gemini Neon Medium/High)* | No | Standard API + React/TS features, scoped bug fixes, integrations |
| **Cleanup / boilerplate PR** | **GPT / Codex (Medium)** *(alt: Gemini Hydrogen / lightweight)* | No | Dead-code removal, test dedup, mechanical refactors, doc/spec sync |

For surrounding cycle stages (include as a short reminder in the cycle header if helpful):
- **`grill`:** Opus (High) or Gemini Carbon (High)
- **`spec-author` / `cycle-plan`:** Sonnet (High) or Gemini Neon (Medium/High)
- **`slop-audit` (Cooldown):** Opus (High) or Gemini Carbon (High) — prefer a different model family than the one that authored most of the cycle's PRs
- **`retro` / `release-promote` / `handoff`:** Sonnet (Low/Medium) or Gemini Hydrogen / lightweight
