---
name: grill
description: >-
  Run a focused design interview for one or a small batch of M/L features
  before writing specs, saving settled decisions to .plans/grill-notes.md and
  durable choices to docs/glossary.md and docs/adr/.
---

# Grill (Design Interview)

Use this skill before writing specs for medium/large features, new domain
concepts, or architectural changes. Skip it for small bug fixes (`quick-fix`).
You can grill a single feature or a handful of features (typically 1–4) in one
chat, then hand all of them off together to a single fresh `spec-author` chat.

## Steps

0. **Gather and order the grill queue.**
   - **No features provided:** Skim `BACKLOG.md` (`[high]` entries first) and
     `docs/specs/000-overview.md` for open items, then ask which features the
     user wants to grill in this session (from the backlog or pasted directly).
   - **Mixed checklist pasted (e.g. from Org-mode):** Sort each item into
     **`quick-fix`** (clear bugs/CSS tweaks), **`grill`** (features needing
     design decisions), or **defer**. Offer to park `quick-fix` and deferred
     items in `BACKLOG.md` (quick fixes as `Quick fix:` entries, see Step 2),
     and propose an order for the
     `grill` features (foundational ones first, e.g. tabs before tab
     shortcuts).
   - **Explicit feature(s) provided:** Confirm the list and order.
   - If more than ~4 unrelated features are selected, suggest splitting into
     two grill sessions so context stays sharp. Do **not** start coding.
   - **Resuming an unfinished grill:** if `.plans/next.md` says
     `Next skill: grill`, read `.plans/grill-notes.md` and skip features that
     already have a section there. Confirm the remaining queue.
   - **Bookmark the grill in progress.** Once the queue is agreed, follow
     the in-progress bookmark rule in the global rules (check for an
     existing bookmark first), then write `.plans/next.md` with
     `Last completed: grill started (<Feature 1>, <Feature 2>, ...)`,
     `Next skill: grill`, the full output of `wf models deep`,
     `Plan mode: No`,
     `Prompt: Use the grill skill to continue grilling <Feature 1>, <Feature 2>, ...; settled features are in .plans/grill-notes.md.`,
     `Read first: .plans/grill-notes.md`, and `Waiting on: user answers`.
     This lets the dashboard show the grill as active and lets `next` resume
     an unfinished grill. Step 4 overwrites it with the `spec-author` handoff.
1. **Read before asking.** Inspect `docs/architecture.md`, `docs/glossary.md`,
   existing `docs/adr/` entries, and only the code files directly involved for
   the current feature. Never ask the user anything the codebase already
   answers.
   - **New project check:** if `docs/architecture.md` still shows the
     template's `*(...)*` placeholders, the architecture is not settled yet.
     If the user has not picked a stack, stop and recommend the `brainstorm`
     skill. If the stack is known, grill the architecture as feature 0 before
     anything else: fill in `docs/architecture.md` sections 1–4, write
     `docs/adr/001-stack.md`, and update the `Stack:` line and planned
     build/lint/test commands in `AGENTS.md`.
2. **Grill one feature at a time (in order, within this chat).** For each
   feature in the agreed queue:
   - Interview in short rounds (3–5 concrete questions per round) covering:
     - User-visible behavior, interactions with earlier grilled features, and
       edge cases.
     - Domain boundaries and naming (what should things be called?).
     - Failure modes, permissions, and data/migration impact.
     - Non-goals (what stays out of scope for this cycle).
   - Offer a clear default recommendation for each question when one exists.
   - Challenge hidden complexity: if a proposal duplicates an existing
     subsystem or adds a special case, point it out and suggest a simpler
     module boundary.
   - Once the feature is settled, summarize its decisions in 5–8 bullets,
     **write or append a `## <Feature Name>` section to
     `.plans/grill-notes.md`** (recording scope, settled decisions, edge cases,
     non-goals, and any open questions), and move to the next feature in the
     queue—reusing the decisions just settled.
   - After the last queued feature settles, ask if there is anything else to
     grill before wrapping up.
   - **Quick fixes that come up mid-session:** do not fix them in this chat.
     Park each one in `BACKLOG.md` right away as
     `- B-NNN [bug] [medium] (YYYY-MM-DD, from grill) Quick fix: ...`
     (`[high]` if it gets in the way of daily use), tell the user its ID, and
     keep grilling. By default they wait for the next `cycle-plan`, which
     puts them in the cycle's first PR. Run one sooner in its own fresh
     `quick-fix` chat only when it gets in the way of daily use, or when a
     feature still in the grill queue depends on the fixed behavior (then
     grill that feature in a later session).
3. **Write durable docs only when settled:**
   - Add or refine domain terms in `docs/glossary.md` (plain language a junior
     dev can follow).
   - Write an ADR in `docs/adr/NNN-<slug>.md` **only** for hard-to-reverse
     architectural or domain choices (skip ADRs for routine UI/feature details).
4. **Stop before coding and hand off to `spec-author`.**
   - Confirm `.plans/grill-notes.md` has a clean section for every feature
     grilled in this session.
   - Save `.plans/next.md` for `spec-author` with
     `Read first: .plans/grill-notes.md, docs/specs/_template.md, docs/specs/000-overview.md`
     and `Waiting on: none`.
   - Save the full output of `wf models standard` for the spec-writing model
     hint. Use `deep` for a spec that must address a complex transaction or
     permission boundary. Print the hint with `/plan: No` above a harness-neutral
     one-line prompt (no `/<skill>` or `$<skill>` prefix) for a fresh chat:
     ```text
     Next chat: <wf models output> | /plan: No
     Use the spec-author skill to draft specs from .plans/grill-notes.md (<Feature 1>, <Feature 2>, ...). Expected: <wf models output> | Plan mode: No
     ```
   - If quick fixes were parked this session, list their IDs below that
     prompt and say the next `cycle-plan` will slot them. For any the user
     wants sooner, add a fresh-chat prompt with `wf models standard`:
     `Use the quick-fix skill for B-NNN.`
