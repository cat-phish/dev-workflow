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
2. **Check model match (before editing).** Resolve this PR's saved model hint
   with `wf models <tier> --hint "<saved hint>"` so this step works when invoked
   directly. Choose the fallback tier from the cycle-plan guide. Use the PR's
   saved Plan mode and accept any model and effort in the resolved choices or
   the saved preference. Compare effort when it is known. For a mismatch,
   **pause before making any branch or file edits**:
   - Warn the user which model is running vs. recommended.
   - Save the resolved choices and Plan mode in `.plans/next.md` and use them
     in the copy-pasteable `Next chat:` block for this PR.
   - Ask whether they want to switch chats or continue here anyway.
   *(If the harness does not expose your model or effort level, skip this
   warning rather than guessing.)*
3. **Branch off `dev`.** Check `git status` and create/switch to the PR's
   branch off `dev`. Set the PR `Status:` to `in-progress` in
   `.plans/cycle-current.md`.
4. **Tests first.** Write or update failing tests naming the spec behavior IDs
   (for example `test_TAGSCRIPT_4_*`). Keep unit tests isolated from heavy DB
   resets where possible.
5. **Implement minimally.** Follow `AGENTS.md` and `docs/architecture.md`
   layering rules (and the `ponytail` skill—smallest complete change, no
   unrequested abstractions—on harnesses without Ponytail hooks). Prefer
   extracting a shared helper over copy-pasting >25 lines. Log out-of-scope
   bugs or ideas in `docs/backlog.md`—do not fix them here.
6. **Checkpoint continuously.** Tick `- [x]` items in `.plans/cycle-current.md`
   as each sub-step completes. If you need to pause (large context, usage cap,
   blocked question), fill in the PR's `Resume:` line so another harness can
   continue cold.
7. **Sync contracts in the same PR.** Regenerate OpenAPI/schemas/TS clients if
   models changed, update `docs/api/` (and `docs/CHANGELOG.md` / `docs/README.md`
   if user-facing; **never edit root `README.md` or `CHANGELOG.md`**).
8. **Verify & finish.** Run the PR's targeted verify command, linters, and
   `scripts/spec.py lint`. Commit with the user's git identity only (no AI
   co-author trailers), merge locally back into `dev`, and delete the local
   feature branch (unless the user asked to keep the branch open for review).
   Mark the item `done`, clear `Resume:`, remove `.plans/handoff.md` if this PR
   resumed from a handoff, and resolve the next item's model hint as in step 2.
   Save the full output and the next item's Plan mode in `.plans/next.md`.
   Use the same choices and Plan mode in the line above the fresh-chat prompt:
   ```text
   Next chat: <full wf models output> | /plan: Yes/No
   Use the pr-implement skill on PR <N> (<Title>) from .plans/cycle-current.md.
   ```
   If all PRs in a multi-PR build cycle are done, use `wf models deep` with
   `/plan: No` and the prompt `Use the slop-audit skill on the current cycle in .plans/cycle-current.md.`
   For a Cooldown cleanup or single-PR follow-up, go straight to `retro` with
   `wf models standard` or `release-promote` with `wf models light`, both with
   `/plan: No`.
