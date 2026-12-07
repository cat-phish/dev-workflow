---
name: pr-implement
description: >-
  Implement one atomic PR from .plans/cycle-current.md in a fresh chat with
  tests first, same-PR docs/schema sync, and live disk checkpoints.
---

# PR Implement

Execute **one scoped task ("PR") only** per chat session so context stays small and clean. Do **not** open a GitHub Pull Request into `dev` unless the user explicitly asks for one.

## Steps

1. **Load only what this PR needs.** Read the PR block in
   `.plans/cycle-current.md` (and `.plans/handoff.md` if resuming), read only
   the cited files, and pull spec behaviors with
   `python3 scripts/spec.py show <ID> -s Behavior`.
2. **Branch off `dev`.** Check `git status` and create/switch to the PR's
   branch off `dev`. Set the PR `Status:` to `in-progress` in
   `.plans/cycle-current.md`.
3. **Tests first.** Write or update failing tests naming the spec behavior IDs
   (for example `test_TAGSCRIPT_4_*`). Keep unit tests isolated from heavy DB
   resets where possible.
4. **Implement minimally.** Follow `AGENTS.md` and `docs/architecture.md`
   layering rules. Prefer extracting a shared helper over copy-pasting >25 lines.
   Log out-of-scope bugs or ideas in `docs/backlog.md`—do not fix them here.
5. **Checkpoint continuously.** Tick `- [x]` items in `.plans/cycle-current.md`
   as each sub-step completes. If you need to pause (large context, usage cap,
   blocked question), fill in the PR's `Resume:` line so another harness can
   continue cold.
6. **Sync contracts in the same PR.** Regenerate OpenAPI/schemas/TS clients if
   models changed, update `docs/api/` (and `docs/CHANGELOG.md` / `docs/README.md`
   if user-facing; **never edit root `README.md` or `CHANGELOG.md`**).
7. **Verify & finish.** Run the PR's targeted verify command, linters, and
   `scripts/spec.py lint`. Commit with the user's git identity only (no AI
   co-author trailers), merge locally back into `dev`, and delete the local
   feature branch (unless the user asked to keep the branch open for review).
   Mark the item `done`, clear `Resume:`, and print a one-line prompt to start
   the next item in a **fresh chat**.
