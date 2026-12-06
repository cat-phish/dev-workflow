---
name: retro
description: >-
  Run a short Cooldown retrospective to turn recurring agent mistakes or token
  waste into automated checks first, skill improvements second, and AGENTS.md
  edits last.
---

# Cycle Retro

Run this at the end of Cooldown (10 minutes max) to stop repeated agent failure
modes from recurring next cycle.

## Strict Fix Priority (Follow in Order)
1. **Structural / Automated Guardrail (Best):** Fix the root cause with a
   shared package, shared UI component, TypeScript/pyright type constraint,
   linter rule, `import-linter`/`dependency-cruiser` check, or introspection
   test.
2. **Skill or Script Improvement:** Tighten a `dev-workflow` skill or `spec.py`
   lint check so the process prevents the mistake automatically.
3. **`AGENTS.md` Edit (Last Resort):** Add a concise rule *only* if (1) and (2)
   cannot enforce it. **Always check for obsolete rules to delete** so
   `AGENTS.md` stays short (< 150 lines).

## Steps

1. **Gather signals.** Review the recent `.plans/audits/*.md` report, git log
   of fixup/revert commits in the cycle, and any friction the user mentions.
2. **List top 3–5 friction points** (what happened, root cause, and which
   priority tier 1/2/3 fixes it).
3. **Check `AGENTS.md` health:** Flag any rule that is now enforced by code or
   tests and can be deleted.
4. **Propose concrete changes** (either small edits in this repo or follow-up
   edits in `~/code/dev-workflow`) and ask the user which ones to apply now.
5. **Cleanup reminder:** Remind the user to clear or archive completed files in
   `.plans/` once durable items are in `docs/backlog.md`, `docs/adr/`, or
   `docs/security/`.
