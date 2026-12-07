---
name: spec-author
description: >-
  Draft or amend a structured specification under docs/specs/ with numbered
  behavior IDs, acceptance checks, and scripts/spec.py lint verification.
---

# Spec Author

Use this skill to turn a settled design or backlog item into a formal spec
before implementation starts.

## Steps

1. **Check existing context.** Read `docs/specs/_template.md`,
   `docs/specs/000-overview.md`, and any neighboring specs via
   `python3 scripts/spec.py show <ID> -s Behavior` (avoid reading whole files
   when one section is enough).
2. **Draft or amend the spec.** Place new specs in the matching folder under
   `docs/specs/` (for example `core/C-<NAME>.md`, `features/F-<NAME>.md`).
   - Set `Status: Draft`. **Only the human moves a spec to `Approved`.**
   - Write numbered, testable behaviors (`<NAME>-1: ...`) with concrete inputs,
     outputs, and error cases.
   - Include `Interfaces`, `Security & safety`, `Non-goals`, `Open questions`,
     and `Tasks`.
   - Use plain, concrete language a junior developer can read without guessing.
3. **Never guess.** Put unresolved user-facing or domain questions under
   `## Open questions` and flag them clearly for the user.
4. **Keep indexes in sync.** Update `docs/specs/000-overview.md` and link the
   backlog entry in `docs/backlog.md` if applicable.
5. **Validate.** Run `python3 scripts/spec.py lint` and fix any format errors.
6. **Exit cleanly.** List the open questions (if any), ask the user to review
   and approve the spec, save `.plans/next.md` (with `Waiting on: human review
   and approval of <spec path>`), and print a `Next chat:` line (`Sonnet (High)`
   or `Gemini Neon (Medium/High)` | `/plan: No`) above a harness-neutral
   one-line prompt (`Use the cycle-plan skill ...` or `Use the pr-implement
   skill ...`, no `/<skill>` or `$<skill>` prefix) for a fresh chat once
   approved.
