---
name: spec-author
description: >-
  Draft or amend one or more structured specifications under docs/specs/ (from
  .plans/grill-notes.md or a direct prompt) with numbered behavior IDs,
  acceptance checks, and scripts/spec.py lint verification.
---

# Spec Author

Use this skill to turn settled design decisions (from `.plans/grill-notes.md`
or a direct prompt) into formal Draft specs before implementation starts. You
can draft a single spec or a small batch of grilled features (one spec file per
feature) in one chat.

## Steps

1. **Check existing context.**
   - If `.plans/grill-notes.md` exists (or is referenced in `.plans/next.md` or
     the user's prompt), read it first so every settled decision carries over
     verbatim without re-asking.
   - Read `docs/specs/_template.md`, `docs/specs/000-overview.md`, and any
     neighboring specs via `python3 scripts/spec.py show <ID> -s Behavior`
     (avoid reading whole files when one section is enough).
2. **Draft or amend one spec file per feature.**
   - Work in dependency order (foundational features first) so later specs can
     cross-reference earlier behavior IDs cleanly.
   - Place each spec in the matching folder under `docs/specs/` (for example
     `core/C-<NAME>.md`, `features/F-<NAME>.md`).
   - Set `Status: Draft`. **Only the human moves a spec to `Approved`.**
   - Write numbered, testable behaviors (`<NAME>-1: ...`) with concrete inputs,
     outputs, and error cases.
   - If the feature talks to a device or an outside service, say what happens
     when it fails, when it never answers, and when it connects but sends
     nothing. Give each wait a time limit.
   - Include `Interfaces`, `Security & safety`, `Non-goals`, `Open questions`,
     and `Tasks`.
   - Use plain, concrete language a junior developer can read without guessing.
3. **Never guess.** Put unresolved user-facing or domain questions under
   `## Open questions` and flag them clearly for the user.
4. **Keep indexes in sync.** Update `docs/specs/000-overview.md` and link each
   matching backlog entry in `BACKLOG.md` if applicable.
5. **Validate and clean up scratch notes.**
   - Run `python3 scripts/spec.py lint` and fix any format errors.
   - Once all features from `.plans/grill-notes.md` are captured in their Draft
     specs, delete `.plans/grill-notes.md` (or remove only the completed
     sections if some items were intentionally left for later).
6. **Exit cleanly.** List all drafted/amended spec paths and any open
   questions, ask the user to review and approve them, save `.plans/next.md`
   (with `Waiting on: human review and approval of <spec path(s)>`), and print
   a `Next chat:` line above a harness-neutral one-line prompt
   (`Use the cycle-plan skill ...` or `Use the pr-implement skill ...`, no
   `/<skill>` or `$<skill>` prefix) for a fresh chat once approved.
   - For cycle planning, use `wf models standard` and `/plan: No`. For a
     direct implementation handoff, use the tier and plan flag from the
     cycle-plan skill's model guide.
