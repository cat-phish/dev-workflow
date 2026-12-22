# Backlog

Ideas, bugs, tech debt, and open questions found outside the current task.
Append here instead of expanding an in-progress PR.

## Rules
- Format: `- B-<NNN> [idea|bug|debt|question] [high|medium|low] (YYYY-MM-DD, from <source>) Summary.`
- The priority tag is optional; an entry without one counts as `medium`. Give
  every new entry a priority, `[medium]` unless there is a reason to pick
  `[high]` (blocks daily use or other work) or `[low]` (polish, unlikely edge cases).
- Start the summary with `Quick fix:` when the item fits the `quick-fix` lane
  (under an hour, 1–3 files). `next` lists open `Quick fix:` entries so parked
  fixes are not forgotten.
- Extra context goes on indented lines beneath the entry.
- Never reuse an ID; take the next number after the highest in the file.
- When picked up, link the spec or PR (`-> F-NAME` or `-> <sha>`) and move to **Done** (prune old Done entries into `docs/archive/` at cycle close).
- Filter or lint: `python3 scripts/spec.py backlog [--tag debt] [--priority high]` / `python3 scripts/spec.py lint`.

## Ideas


## Issues
- B-001 [bug] [medium] (2026-12-11, from morning-plan) `wf doctor` still warns that Antigravity `agentMode` is missing in `~/.gemini/antigravity-cli/settings.json` after the `wf sync-global` step was ticked; run it again and fix `sync-global` in scripts/wf.py if the warning stays

## Tech debt

## Questions

## Done
- B-004 [idea] [low] (2026-12-21, from chat) Quick fix: zsh tab completion for `wf`. Add `wf completion zsh`, which prints a `_wf` function built from the argparse subcommands and flags. The nix-managed `~/.zshrc` then loads it with `source <(wf completion zsh)` after `compinit` (handoff for the nix config repo). -> fixed 2026-12-21
- B-003 [bug] [medium] (2026-12-21, from quick-fix) Quick fix: `brainstorm`, `quick-fix`, and `security-audit` write no `.plans/` state until they finish, so the dashboard shows the project as idle and a closed session leaves no reminder; also nothing stops a new skill from overwriting an unfinished task's bookmark -> fixed 2026-12-21
- B-002 [bug] [medium] (2026-12-21, from grill) Quick fix: the dev-dashboard shows a project as idle while a grill session is running, because `grill` writes no `.plans/` state file until its handoff at the end -> fixed 2026-12-21
  - `dev-dashboard` `readStage` (`project-plans.js`) reads only `.plans/next.md`, then `handoff.md`, then `cycle-current.md`. A grill in progress has none of these.
  - Proposed fix: in `skills/grill/SKILL.md` Step 0, once the queue is agreed, write `.plans/next.md` with `Next skill: grill`, `Last completed: grill started (<features>)` and `Waiting on: user answers`; Step 4 overwrites it with the `spec-author` handoff.
  - Alternative: teach `dev-dashboard` to show a "grilling" stage from `.plans/grill-notes.md`. Rejected for now: it adds a rule to another repo, and the notes file stays after the grill ends.
