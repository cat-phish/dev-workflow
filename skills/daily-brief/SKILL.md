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
- Read at most **12 targeted files** total across changed repos and run at most
  **2 targeted web searches** (only if a concrete technical question needs it).
  Reading `open-findings.md` does not count toward the 12-file repo cap.
- Spawn **0 subagents**. Keep the finished brief under **180 lines** and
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
   - Read `Open findings path` if it exists so you know which prior findings
     are still open.
2. **Focused investigation.** For each repo listed in the digest (skipping all
   others):
   - Review the recent commits, diffs (`git -C <repo> diff` / `git -C <repo> show`),
     dirty files, and active `.plans/` notes.
   - Check whether any existing item for that repo in `open-findings.md` was
     fixed in today's changes. **Never inspect untouched repos** just to
     re-check old open findings.
   - Pick **1–2 high-value follow-up angles** per active repo: e.g. a subtle
     edge case in today's diff, a cleaner library/pattern for tomorrow's next
     PR, or an unresolved backlog question directly tied to today's work.
3. **Write the brief** to the exact `Target brief path` under
   `~/code/briefs/docs/YYYY/MM-Month/WNN/YYYY-MM-DD.md` (append an
   `## Update (HH:MM)` section if a brief already exists for today):
   - **Summary** (3–5 bullets across active repos)
   - **Still Open (from previous briefs)** *(only include if `open-findings.md`
     has notable unaddressed items; omit when empty)* — briefly mention any
     still-open issues worth keeping on radar (even from untouched repos,
     without inspecting their code) as short 1-line reminders, and point to
     `open-findings.md` for the full list.
   - **Per-Project Findings** (what moved, 1–2 concrete observations or risks,
     and small options table if a decision is needed)
   - **Suggested Next Moves** (small 1–3 step sketch for tomorrow; label any
     item that should go through `grill` vs `quick-fix` vs an existing
     `pr-implement` PR. For every `quick-fix` item, include a copy-pasteable
     one-line prompt starting with `Use the quick-fix skill to ... — stop when
     done, do not start a new cycle or touch unrelated backlog items.`)
   - **Workflow Hygiene** *(only include if `wf brief --context` reported a
     `Global wf doctor warnings` section; omit completely when clean)* — list
     each warning and its suggested fix (usually `wf sync-global`).
   - **Open Questions** (≤ 4 crisp decisions for the user)
4. **Update `open-findings.md`** at the exact `Open findings path` (keep it a
   short-lived triage inbox, not a second backlog):
   - Group open items by repo, 1–2 lines each:
     `- [YYYY-MM-DD] <issue> (<file:line>)`
   - Remove items confirmed fixed in today's changed repos.
   - Leave items for untouched repos unchanged.
   - Add new unaddressed findings from today that are worth keeping on radar.
   - Flag items older than 14 days with `(stale — promote to BACKLOG.md or drop)`.
   - Keep the file under **20 items / 80 lines** total.
5. **Update state.** Only after both files are saved, run:
   `wf brief --mark-done`
