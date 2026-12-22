---
name: morning-plan
description: >-
  Triage the daily brief's open findings into a short cross-repo plan at
  ~/code/.plans/morning.md: one numbered step per fix, each with its skill,
  model tier, and a paste-ready prompt for its own fresh chat. Use when the user
  says "morning plan", "brief plan", or "make a plan from the brief".
---

# Morning Plan

Run this from `~/code` in the morning, after reading the daily brief. It plans
the day's small fixes across repos. It does not fix anything itself.

Keep the morning short: most findings belong in a backlog. Sort every finding
yourself, suggest the split, and let the user override it in one reply.

`~/code/.plans/morning.md` is the cross-repo counterpart of a repo's
`.plans/next.md`. A repo's own cycle work stays in that repo's `.plans/`.

## Guardrails

- Only write `~/code/.plans/morning.md`, `~/code/.plans/archive/`,
  `~/code/briefs/docs/open-findings.md`, and a project repo's `BACKLOG.md`.
  Do not edit anything else in project repos.
- Read `open-findings.md`, the current `morning.md`, and only the relevant sections of the latest brief. Read a
  repo file only when a step's prompt would be wrong without it.
- Do not start a cycle or pull existing backlog items into the plan. Use the
  inbox for new candidates and the current plan for unfinished work. Briefs
  and archived plans are records, not queues.

## Steps

1. **Find the inputs.** Find the newest dated brief under
   `~/code/briefs/docs/YYYY/MM-Month/WNN/` and read
   `~/code/briefs/docs/open-findings.md`. Use the brief only for context on
   inbox items and to check for a run failure. If it is titled
   `Daily Brief Failed` or ends with a `## Run Error` section, propose a step
   to fix the run unless the current plan already covers it.
2. **Reconcile the current plan.** Carry its unticked steps unless the brief
   confirms they are fixed. Skip any inbox item already covered by a plan
   step, a backlog entry, or `## Accepted behavior (do not re-raise)`.
   A ticked step stays done even if the latest brief still mentions it.
3. **Suggest the split, then wait.** Put each finding and carried step in one
   of two lists:
   - **Today:** only what cannot wait: broken tooling that blocks work, release
     blockers, security holes, and bugs that lose data or break daily use.
     Usually 0–3 items. An empty list is fine.
   - **Backlog:** everything else, including cleanups, test gaps, polish,
     unlikely edge cases, and design questions.

   Reply with both lists, numbered continuously, one plain line per item with a
   short reason. Give each backlog item a suggested priority (`high`, `medium`
   or `low`; `medium` unless there is a reason). Do not ask the open questions behind backlog items. End with:
   "Reply `ok`, or say which numbers to move or drop." Write nothing from the
   split until the user answers.
4. **Apply the answer.**
   - Backlog items: add one line each to that repo's `BACKLOG.md` (or the
     backlog path in its `.workflow.toml`; create it if missing), under
     `## Issues`, `## Tech debt`, `## Ideas`, or `## Questions`. Use the format
     `scripts/spec.py lint` accepts, numbering from the highest existing
     `B-NNN`: `- B-012 [bug] [medium] (YYYY-MM-DD, from morning-plan) Summary
     with file:line` (tags: `bug`, `debt`, `idea`, `question`; priority:
     the one the user approved). Commit only that
     file with the subject `docs: add backlog items from brief plan`. Then
     delete the item from `open-findings.md`.
   - Items the user says are intended behavior: delete them from
     `open-findings.md` and add them under `## Accepted behavior (do not
     re-raise)`.
   - Other dropped items: delete them from `open-findings.md`.
5. **Write `~/code/.plans/morning.md`** in the format below, with steps for
   Today items only.
   - Archive an earlier day's plan at `~/code/.plans/archive/morning-YYYY-MM-DD.md`
     when saving its replacement. On a same-day rerun, keep completed steps
     ticked and preserve their step numbers.
   - After the plan is saved, remove its Today items and any confirmed
     duplicates of completed or backlogged work from `open-findings.md`.
     Unticked Today work carries forward in the plan itself.
   - One step per chat-sized task. Order: broken tooling first, then release
     blockers, then bugs.
   - Tier each step with the `cycle-plan` model guide and run `wf models
     <tier>` once per tier used. Put the tier lines in `## Models`.
   - Every prompt names the repo, ends with `— stop when done, do not start a
     new cycle or touch unrelated backlog items.`, and tells the agent to tick
     the step in `~/code/.plans/morning.md` when it is done.
6. **Reply** with the step table, any decisions that block a Today step, and a
   `Next chat:` line for step 1. If there are no Today items, say so and skip
   the `Next chat:` line. Do not write any repo's `.plans/next.md`.

## `~/code/.plans/morning.md` Format

```markdown
# Morning Plan — YYYY-MM-DD

- **Brief:** <path to the brief>
- **Updated:** YYYY-MM-DD HH:MM

## Models

- **light:** <full `wf models light` line>
- **standard:** <full `wf models standard` line>
- **deep:** <full `wf models deep` line>

## Decisions needed

1. <repo>: <question>. Blocks step <N>.

## Steps

Run each step in its own fresh chat. Tick the box when the step is done.

- [ ] **1. <repo> — <task>** (`<skill>`, <tier>, /plan: No)
  - Prompt: `Use the <skill> skill in ~/code/<repo> to ... Then tick step 1 in ~/code/.plans/morning.md — stop when done, do not start a new cycle or touch unrelated backlog items. Expected: <tier's wf models line> | Plan mode: No`
```
