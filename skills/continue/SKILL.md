---
name: continue
description: >-
  Pick up where the last session left off by reading .plans/next.md (or
  inferring state from .plans/handoff.md, .plans/cycle-current.md, and git),
  showing a short recap with model and /plan checks, and starting the next
  skill after user confirmation. Use when the user says "continue", "pick up
  where I left off", "what's next", or resumes work in a fresh chat.
---

# Continue

Use this skill at the start of a fresh chat when picking up work later or the
next day without digging through old chat history.

## Steps

1. **Locate the target repo.**
   - If the current working directory is inside a git repo, inspect that repo.
   - If invoked from a multi-repo parent folder (such as `~/code`, not itself a
     git repo), run `wf next --all` (or scan child repos for `.plans/next.md`,
     `.plans/handoff.md`, or `.plans/cycle-current.md`). Show the active repos
     ordered by most recent activity and ask which project to continue (or
     confirm if only one repo has active state).
2. **Resolve what is next (read-only).** Run `wf next` if available, plus
   `git branch --show-current`, `git status --short`, and
   `git log -n 3 --oneline`. Follow this priority chain:
   1. **`.plans/next.md`** — primary bookmark written at the end of the last
      session.
   2. **`.plans/handoff.md`** — mid-task pause checkpoint if `next.md` is
      missing.
   3. **Fallback inference** (when neither exists or `next.md` is stale):
      - Active `.plans/cycle-current.md`: pick any `paused` or `in-progress` PR
        first (`pr-implement`), otherwise the first `todo` PR (`pr-implement`).
        If all PRs are `done`, check `.plans/audits/` for a cycle audit newer
        than the cycle base SHA: no audit -> `slop-audit`; audit with unaddressed
        `Fix now` items -> `quick-fix` (Cooldown cleanup); otherwise -> `retro`.
      - Unmerged feature branch or dirty working tree -> summarize the branch
        and changed files and ask how to proceed.
      - Draft specs (`Status: Draft`) in `docs/specs/` -> list specs waiting for
        human review and approval.
      - Clean `dev` ahead of `testing` or `main` -> suggest `release-promote`.
      - Nothing pending -> say the repo looks caught up and list the top 3–5
        items from `docs/backlog.md` (or `.workflow.toml`'s `specs.backlog`) if
        present.
3. **Check freshness and human gates (never trust a stale bookmark blindly).**
   - If `.plans/next.md` references a PR in `.plans/cycle-current.md`, verify
     that PR is not already marked `done`. If it is, advance to the actual next
     step and note the discrepancy.
   - If `Waiting on:` names a human gate (for example, human review and approval
     of a Draft spec), read the referenced file's status line to check whether
     the gate is now cleared or still waiting.
   - If the current git branch or uncommitted changes conflict with the
     bookmark, call that out clearly.
4. **Check model, effort, and `/plan` match.**
   - Compare your current model, reasoning effort, and `/plan` mode (when
     exposed by the harness) against the recommended `Model` and `Plan mode` in
     `.plans/next.md` (or `.plans/cycle-current.md`).
   - If mismatched, highlight the mismatch clearly in the recap and print a
     copy-pasteable `Next chat:` block (`Use the continue skill.` plus the
     resolved prompt) so the user can switch chats if they prefer.
   - *(If the harness does not expose your model or effort level, skip the
     mismatch warning rather than guessing.)*
5. **Show a short recap and WAIT for user OK.**
   - Print a concise 5–8 line summary covering:
     - **Where you left off:** repo, branch, and last completed work (plus any
       dirty files or stale-bookmark note).
     - **Up next:** target skill and resolved task/prompt.
     - **Model & `/plan`:** recommended setting (plus mismatch warning if any).
     - **Waiting on:** *(only include if a human gate is still open)*.
   - Ask whether to proceed here, switch models/chats, or do something else.
   - **Do not edit files, switch branches, or execute the target skill until
     the user confirms.**
6. **Execute on confirmation.**
   - Once the user says yes, read the target skill's `SKILL.md` (if not already
     in context) and follow its steps for the resolved prompt.
   - When the resumed task completes, update `.plans/next.md` with the new next
     step (or delete `.plans/next.md` if no next step remains), and remove
     `.plans/handoff.md` if this session finished a paused handoff.

## `.plans/next.md` Format

Every workflow stage that prints a `Next chat:` block writes `.plans/next.md`
using this exact field layout so both humans (`agent-docs-viewer`) and `wf next`
can read it reliably:

```markdown
# Next Step

- **Updated:** YYYY-MM-DD HH:MM
- **Branch:** <branch> (at `<short-sha>`)
- **Last completed:** <1-line summary of what just finished>
- **Next skill:** <skill-name | none>
- **Model:** <Model (Effort)> (alt: <Alt>)
- **Plan mode:** Yes | No
- **Prompt:** <harness-neutral one-line prompt>
- **Read first:** <comma-separated file paths, or none>
- **Waiting on:** <human gate or blocker, or none>
```
