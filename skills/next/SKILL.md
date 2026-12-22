---
name: next
description: >-
  Pick up where the last session left off by reading .plans/next.md (or
  inferring state from .plans/handoff.md, .plans/cycle-current.md, and git),
  showing a short recap with model and /plan checks so you can switch models
  before starting, and running the next skill after user confirmation. Use when
  the user says "next", "continue", "pick up where I left off", "what's next",
  or invokes /next or $next in a fresh chat.
---

# Next

Use this skill at the start of a fresh chat when picking up the next workflow
step without copy-pasting prompts or digging through old chat history.

## Steps

1. **Locate the target repo.**
   - If the current working directory is inside a git repo, inspect that repo.
   - If invoked from a multi-repo parent folder (such as `~/code`, not itself a
     git repo), run `wf next --all` (or scan child repos for `.plans/next.md`,
     `.plans/handoff.md`, or `.plans/cycle-current.md`). Show the active repos
     ordered by most recent activity and ask which project to continue (or
     confirm if only one repo has active state).
   - From `~/code`, also read `~/code/.plans/morning.md` if it is from today.
     Offer its first unticked step (written by the `morning-plan` skill) next
     to the active repos. Use that step's prompt, tier, and `/plan` setting.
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
      - Clean `dev` ahead of the release base -> suggest `release-promote`.
        Resolve the base using the test target rules in that skill before
        choosing the branch to compare. With a testing branch, compare `dev`
        to `testing` only. `testing` being ahead of `main`, or unticked
        checklist items, is not pending work: never suggest releasing to `main`.
      - Nothing pending -> say the repo looks caught up and list the top 3–5
        items from `BACKLOG.md` (or `.workflow.toml`'s `specs.backlog`) if
        present, `[high]` entries first.
3. **Check freshness and human gates (never trust a stale bookmark blindly).**
   - If `.plans/next.md` references a PR in `.plans/cycle-current.md`, verify
     that PR is not already marked `done`. If it is, advance to the actual next
     step and note the discrepancy.
   - If `Waiting on:` names a human gate (for example, human review and approval
     of a Draft spec), read the referenced file's status line to check whether
     the gate is now cleared or still waiting.
   - If the current git branch or uncommitted changes conflict with the
     bookmark, call that out clearly.
   - If `.plans/next-parked.md` exists, mention its `Last completed` line in
     the recap: that task was parked and returns when the current one ends.
   - If a `release-promote` bookmark names a testing branch or environment,
     check it against the test target rules in that skill and correct stale
     release instructions.
4. **Check model, effort, and `/plan` match.**
   - For the resolved task, show an option for each of Claude Code, Codex, and
     Antigravity. Use the three choices in the saved hint when present. For an
     incomplete hint, keep the saved preference visible and show the
     `Options` from `wf next` (or `model_options` from its JSON output).
     If the freshness check changes the task or `wf next` could not supply
     options, run `wf models <tier> --hint "<saved hint>"` for the resolved
     task, or `wf models <tier>` if it has no saved hint.
   - If a saved Light hint understates the verification work, show
     `wf models standard` alongside the saved preference. Use the
     cycle-plan model guide when judging the verification scope.
   - Compare your current model, reasoning effort, and `/plan` mode (when
     exposed by the harness) against those choices and the resolved Plan mode.
     Both the saved preferences and the added model and effort pairs are matches.
   - If mismatched, highlight the mismatch clearly in the recap and let the user
     know they can **switch model, effort, or `/plan` right here** (for example
     via `/model` or `/plan`) before replying `yes`, or switch to another
     harness/chat using a copy-pasteable `Next chat:` fallback with all three
     choices and the resolved Plan mode (`Use the next skill.` plus the
     resolved prompt).
   - *(If the harness does not expose your current model or effort level, skip
     the mismatch warning rather than guessing, while still showing the
     recommended `Model` and `/plan` clearly in Step 5 so the user can adjust
     before confirming.)*
5. **Show a short recap and WAIT for user OK.**
   - Print a concise 5–8 line summary covering:
     - **Where you left off:** repo, branch, and last completed work (plus any
       dirty files or stale-bookmark note).
     - **Up next:** target skill and resolved task/prompt.
     - **Model & `/plan`:** recommended setting (plus mismatch warning if any).
     - **Parked quick fixes:** open `Quick fix:` entries in `BACKLOG.md`
       (`[high]` first, at most 5 IDs, plus how many more). Each runs in its
       own fresh chat (`Use the quick-fix skill for B-NNN.`). Skip the line
       when there are none.
     - **Waiting on:** *(only include if a human gate is still open)*.
   - Ask: *"Switch model or `/plan` now if needed, then reply `yes` to proceed
     (or tell me what to do instead)."*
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
- **Model:** <full wf models output for the chosen tier or resolved hint>
- **Plan mode:** Yes | No
- **Prompt:** <harness-neutral one-line prompt>
- **Read first:** <comma-separated file paths, or none>
- **Waiting on:** <human gate or blocker, or none>
```
