---
name: grill
description: >-
  Run a focused design interview before building an M/L feature or major
  refactor, recording agreed terms in docs/glossary.md and hard-to-reverse
  choices in docs/adr/.
---

# Grill (Design Interview)

Use this skill before writing a spec for any medium/large feature, new domain
concept, or architectural change. Skip it for small bug fixes (`quick-fix`).

## Steps

0. **Triage mixed dumps first (skip if the user already gave a single focused
   feature).** If the user pastes a rough checklist mixing bugs, CSS tweaks,
   and feature ideas (e.g. from Org-mode):
   - Sort each item into **`quick-fix`** (clear bugs/tweaks), **`grill`**
     (grouped into 1–2 tightly interacting features per cluster), or **defer**.
   - Offer to log deferred/`quick-fix` items in `docs/backlog.md` (or
     `BACKLOG.md`) and ask which single `grill` feature or cluster to interview
     now. Do **not** grill unrelated items together or start coding.
1. **Read before asking.** Inspect `docs/architecture.md`, `docs/glossary.md`,
   existing `docs/adr/` entries, and only the code files directly involved. Never
   ask the user anything the codebase already answers.
2. **Interview in short rounds.** Ask 3–5 concrete questions per round covering:
   - User-visible behavior and edge cases.
   - Domain boundaries and naming (what should things be called?).
   - Failure modes, permissions, and data/migration impact.
   - Non-goals (what stays out of scope for this cycle).
   Offer a clear default recommendation for each question when one exists.
3. **Challenge hidden complexity.** If a proposal duplicates an existing
   subsystem or adds a special case, point it out and suggest a simpler module
   boundary.
4. **Write durable docs only when settled:**
   - Add or refine domain terms in `docs/glossary.md` (plain language a junior
     dev can follow).
   - Write an ADR in `docs/adr/NNN-<slug>.md` **only** for hard-to-reverse
     architectural or domain choices (skip ADRs for routine UI/feature details).
5. **Stop before coding.** Summarize the settled decisions in 5–8 bullets,
   save `.plans/next.md` for `spec-author`, and print a `Next chat:` line
   (`Sonnet (High)` or `Gemini Neon (Medium/High)` | `/plan: No`) above a
   harness-neutral one-line prompt (`Use the spec-author skill ...`, no
   `/<skill>` or `$<skill>` prefix) for a fresh chat.
