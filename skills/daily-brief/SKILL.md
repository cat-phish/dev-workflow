---
name: daily-brief
description: >-
  Run a bounded, read-only end-of-day research brief from ~/code inspecting only
  projects modified since the last run, saving a plain-language report to
  ~/code/briefs/docs/YYYY/MM-Month/WNN/YYYY-MM-DD.md.
---

# Daily Brief

Run this from `~/code` at the end of a coding day. It is **strictly read-only**
against project repos and strictly bounded to protect subscription usage.

## Budget Guardrails (Hard Limits)
- Never edit code, run test suites, or modify git state in any project repo.
  Only write the daily brief and `open-findings.md` under `~/code/briefs/docs/`.
- Read at most **16 targeted files** total across changed repos and run at most
  **2 targeted web searches** (only if a concrete technical question needs it).
  Reading `open-findings.md` does not count toward the 16-file repo cap.
- Spawn **0 subagents**. Keep the finished brief under **200 lines** and
  `open-findings.md` under **20 items / 80 lines**.
- Write in plain, concrete prose a junior developer can read over coffee (no
  hype, filler, or jargony quips).

## Steps

1. **Detect changed repos only.** Run:
   `wf brief --context`
   - If it outputs `BRIEF_DISABLED`, stop immediately and tell the user
     briefs are turned off on this machine. Do not create the marker file.
   - If it outputs `NO_CHANGES`, stop immediately and tell the user nothing
     changed since the last brief (zero extra reads).
   - Note the exact `Target brief path:` and `Open findings path:` printed by
     the command.
   - Read `Open findings path` if it exists. It is the only carry-over from
     earlier runs. Skip older briefs, archived plans, and the cross-repo plan.
2. **Focused investigation & lightweight audit.** For each repo listed in the
   digest (skipping all others):
   - Start from the digest. Read recent diffs (`git -C <repo> show` / `diff`),
     dirty files, or project plan notes needed to explain a change or resolve
     an inbox item. Skip changes that only record triage or completion.
   - Check whether any existing item for that repo in `open-findings.md` was
     fixed in today's changes. **Never inspect untouched repos** just to
     re-check old open findings.
   - Run a **lightweight diff audit** on today's code changes (especially
     standalone commits or quick fixes that did not go through a Cooldown
     `slop-audit`): look for subtle logic bugs, concurrency or state-machine
     edge cases, N+1 queries or blocking sync I/O on async loops, missing
     security/validation guards or tests, and doc/config/comment mismatches.
     Cite exact `file:line` references for real findings; skip style nitpicks.
   - Pick **1–2 high-value follow-up angles** per active repo if useful: e.g. a
     cleaner pattern for tomorrow's next PR or an unresolved backlog question
     directly tied to today's work.
3. **Write the brief** to the exact `Target brief path` under
   `~/code/briefs/docs/YYYY/MM-Month/WNN/YYYY-MM-DD.md` (append an
   `## Update (HH:MM)` section if a successful brief already exists for today;
   replace a failure-only report after a successful retry):
   - Include `- **Model:** <harness> / <model> (<effort>)` near the top when
     provided (or your current harness/model/effort if known).
   - **Changes and findings** (what moved, audit findings with `file:line`, and
     any inbox items confirmed fixed). Briefly link to the inbox if items
     remain. Keep each finding in one place in the report and leave task
     prompts to `morning-plan`.
   - **Workflow Hygiene** *(only include if `wf brief --context` reported a
     `Global wf doctor warnings` section; omit completely when clean)* — list
     each warning and its suggested fix (usually `wf sync-global`).
4. **Update `open-findings.md`** at the exact `Open findings path` (keep it a
   short-lived triage inbox, not a second backlog):
   - Group open items by repo, 1–2 lines each:
     `- [YYYY-MM-DD] <issue> (<file:line>)`
   - Remove items confirmed fixed in today's changed repos.
   - Leave items for untouched repos unchanged.
   - Add new actionable findings from today, including open decisions. Skip
     accepted behavior, already-backlogged work, and items handled by today's
     changes. Add workflow warnings only when the run found a new actionable issue.
   - Flag items older than 14 days with `(stale — promote to BACKLOG.md or drop)`.
   - Keep the file under **20 items / 80 lines** total.
5. **Update state.** Only after both files are saved, run:
   `wf brief --mark-done`

**Turn budget.** Scheduled runs pass `--max-turns` (default 40). Batch
read-only checks: run several independent `git` commands or file reads in one
turn. Stop investigating by about two-thirds of the budget and keep the last
turns for steps 3–5. After `--mark-done`, reply with a short summary and make no
more tool calls.
