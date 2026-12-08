---
name: retro
description: >-
  Run a short Cooldown retrospective to turn recurring agent mistakes or token
  waste into automated checks first, skill improvements second, and AGENTS.md
  edits last.
---

# Cycle Retro

Run this once at the end of Cooldown (10 minutes max) to stop repeated agent
failure modes from recurring next cycle. `retro` **closes** the cycle—it must
not spin up a new spec or micro-cycle before the current cycle is wrapped up.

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
   Verify that every deferred item from the audit was actually copied into the
   project backlog (`docs/backlog.md` or `.workflow.toml`'s `specs.backlog`) so
   nothing is lost during cleanup.
2. **List top 3–5 friction points** (what happened, root cause, and which
   priority tier 1/2/3 fixes it).
3. **Check `AGENTS.md` health:** Flag any rule that is now enforced by code or
   tests and can be deleted.
4. **Separate immediate guardrails from future product work:**
   - **Apply now (optional):** Small workflow/guardrail edits (linter rule,
     `AGENTS.md` trim, or follow-up edits in `~/code/dev-workflow`).
   - **Record in backlog (do not start a new cycle):** Any product follow-up,
     refactor, or non-trivial test/behavior addition goes into the project
     backlog for a future cycle. Never launch `spec-author` or `cycle-plan`
     from `retro`.
   Ask the user which immediate edits to apply now.
5. **Close the cycle & clean up:** Confirm every accepted follow-up and audit
   deferral is in the backlog, `docs/adr/`, or `docs/security/`, then archive
   or clear completed files in `.plans/`. Save `.plans/next.md` and print a
   `Next chat:` prompt for `release-promote` with `wf models light` and
   `/plan: No`. Use the test target rules in `release-promote` before naming a
   branch or test environment in the prompt. If no release is needed, remove
   `.plans/next.md` (and any stale `.plans/handoff.md`) and stop here.
