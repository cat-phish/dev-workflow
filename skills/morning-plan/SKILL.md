---
name: morning-plan
description: >-
  Turn the latest daily brief into a short cross-repo morning shape-up plan at
  ~/code/.plans/morning.md: one numbered step per fix, each with its skill,
  model tier, and a paste-ready prompt for its own fresh chat. Use when the user
  says "morning plan", "shape up today's brief", or "make a plan from the brief".
---

# Morning Plan

Run this from `~/code` in the morning, after reading the daily brief. It plans
the day's small fixes across repos. It does not fix anything itself.

`~/code/.plans/morning.md` is the cross-repo counterpart of a repo's
`.plans/next.md`. A repo's own cycle work stays in that repo's `.plans/`.

## Guardrails

- Only write `~/code/.plans/morning.md`, `~/code/.plans/archive/`, and
  `~/code/briefs/docs/open-findings.md`. Do not edit project repos.
- Read only the brief, `open-findings.md`, and the old `morning.md`. Read a
  repo file only when a step's prompt would be wrong without it.
- Do not start a cycle or pull backlog items into the plan. Steps come from the
  brief, `open-findings.md`, and unfinished steps of the previous plan.

## Steps

1. **Find the inputs.** Read the newest brief under
   `~/code/briefs/docs/YYYY/MM-Month/WNN/`, then
   `~/code/briefs/docs/open-findings.md`. Skip anything listed under
   `## Accepted behavior (do not re-raise)`. If the brief ends with a
   `## Run Error` section, add a step to fix the brief run first.
2. **Archive the old plan.** If `~/code/.plans/morning.md` exists and is from
   an earlier day, move it to `~/code/.plans/archive/morning-YYYY-MM-DD.md`
   (its date). Carry its unticked steps into the new plan unless the brief
   says they are fixed.
3. **Ask about removals.** If the user says a finding is intended behavior,
   delete it from `open-findings.md`, add it under `## Accepted behavior (do
   not re-raise)`, and leave it out of the plan.
4. **Write `~/code/.plans/morning.md`** in the format below.
   - One step per chat-sized task. Order: broken tooling first, then release
     blockers, then bugs, then small cleanups, then decisions that need `grill`.
   - Tier each step with the `cycle-plan` model guide and run `wf models
     <tier>` once per tier used. Put the tier lines in `## Models`.
   - Every prompt names the repo, ends with `— stop when done, do not start a
     new cycle or touch unrelated backlog items.`, and tells the agent to tick
     the step in `~/code/.plans/morning.md` when it is done.
5. **Reply** with the step table, the open decisions, and a `Next chat:` line
   for step 1. Do not write any repo's `.plans/next.md`.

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
  - Prompt: `Use the <skill> skill in ~/code/<repo> to ... Then tick step 1 in ~/code/.plans/morning.md — stop when done, do not start a new cycle or touch unrelated backlog items.`
```
