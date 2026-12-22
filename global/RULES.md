# Global Agent Rules

These rules apply across every harness (Claude Code, Codex, Antigravity).

- **Part 1** applies to every project.
- **Part 2** applies only to repos that opted into the dev workflow.

# Part 1: Every Project

## Git & Attribution
- Never author or co-author commits as an AI unless explicitly requested for that commit.
- Use only the user's configured git identity: no `Co-Authored-By` AI trailers, no "Generated with ..." lines, and no `--author` overrides. The same applies to PR descriptions.

## Human-Owned User Docs
- Never edit a project's root `README.md`, root `CHANGELOG.md`, or official user-facing release notes unless explicitly asked for that specific file.

## Writing Style (Human-Readable Docs & Briefs)
- Write docs, specs, ADRs, API guides, and briefs in plain, concrete language that a junior developer or recent CS graduate can follow without guessing.
- Avoid AI filler, hype, marketing words ("seamless", "robust", "delve", "leverage", "game-changer"), clever puns, and dramatic headers.
- State what a component does, why it exists, and give concrete examples.

## Voice Dictation
- The user frequently uses voice dictation (PC and phone). Silently infer obvious homophones or transcription slips from technical context (for example, "slot" -> "slop"); only ask when ambiguity could change a design or code decision.

## Pasted Prompts With an `Expected:` Line
- A pasted prompt may end with `Expected: <models> | Plan mode: Yes/No`. Before you read or edit anything, compare it with your own model, reasoning effort, and plan mode.
- If any of them differ, name what differs and wait for the user to confirm or switch. If your harness does not tell you one of them, show the expected value once and ask the user to confirm it.
- If `Plan mode: Yes` and you are still not in plan mode, show a plan and wait for approval before editing any file.

## Token & Context Hygiene
- Keep chat replies concise and direct. Do not repeat file contents already in context; read only the lines or spec sections needed.
- If the sandbox blocks an authorized Git write, identify the exact failed command and confirm the restriction. Use the harness's approval path for that command when available. Continue in-scope inspection and verification that can run safely without the Git write. If approval is denied or unavailable, report which steps remain blocked and what you verified.
- Background jobs and subagents: wait for completion notifications rather than polling; never wake an idle agent just to ask for status. At most 2 helper agents at once; use cheaper/faster models for read-only search.
- Suggest `/compact` or a fresh chat only when context is genuinely large at a natural break; never right after a compact or a small task, and do not repeat if ignored.

# Part 2: Dev Workflow Repos Only

Apply Part 2 only if the repo root contains `.workflow.toml`. Otherwise ignore all of Part 2: do not use workflow skills unless the user asks for one by name, do not create `.plans/` or other workflow files, and follow the repo's own branching and docs conventions.

## Branching & Merging
- Solo-dev local-merge workflow: "PR" in plans and skills means one small, scoped unit of work—**not** a GitHub Pull Request for every step.
- Never open (or tell the user to open) a GitHub PR into `dev` unless explicitly requested. Reserve GitHub PRs for `testing -> main` releases or large/risky changes where the user asks for remote review.
- For normal tasks: use a short-lived local branch off `dev` (or commit straight to `dev` for trivial 1-commit fixes). Once checks pass, merge locally into `dev` and delete the local branch so unmerged branches do not pile up.

## Docs
- Keep agent-maintained reference drafts in `docs/README.md` and `docs/CHANGELOG.md` so the user can hand-write public docs from them.
- Define project-specific terms in `docs/glossary.md`.
- Backlog entries use `- B-<NNN> [idea|bug|debt|question] [high|medium|low] (YYYY-MM-DD, from <source>) Summary.` The priority tag is optional and counts as `medium` when missing. When you add an entry, suggest a priority: write `[medium]` unless you have a reason for `[high]` (blocks daily use or other work) or `[low]` (polish, unlikely edge cases), and name the priority you picked in your reply so the user can change it. Start the summary with `Quick fix:` when the item fits the `quick-fix` lane (under an hour, 1–3 files).

## Cycles, Handoffs & Model Hints
- Never start a new sprint/cycle, create `.plans/cycle-current.md`, or pull unrelated backlog items into a plan unless the user explicitly asks to run `cycle-plan` or start a cycle. Treat daily-brief follow-ups and localized fixes as `quick-fix` scope by default and stop cleanly once the requested fix is verified and committed.
- Never run two separate tasks/PRs in one chat, and never start coding in the same chat used for design grilling. After saving a plan, spec, handoff, or completing a step in an **already-active** multi-step sequence (an existing `.plans/cycle-current.md`, an approved spec awaiting `cycle-plan`, or a Cooldown gate), print a short `Next chat:` line with the recommended **model, reasoning effort, and `/plan` flag** followed by a harness-neutral one-line prompt the user can paste into any fresh chat (use `Use the <skill> skill ...`, never a harness-specific `/<skill>` or `$<skill>` prefix). When `/plan: Yes`, start the prompt with `/plan ` (Claude Code, Codex, and Antigravity all enter plan mode from it); `[/plan ]` in a skill template means exactly this. End the prompt with ` Expected: <same models> | Plan mode: Yes/No` so the receiving agent can check it. Do **not** invent a `Next chat:` task from `BACKLOG.md` / `docs/backlog.md` after a standalone fix.
- Whenever you print a `Next chat:` block inside a project repo, **also write/overwrite `.plans/next.md`** using the fields defined in the `next` skill (`Updated`, `Branch`, `Last completed`, `Next skill`, `Model`, `Plan mode`, `Prompt`, `Read first`, `Waiting on`) so the user can resume later with `Use the next skill` (or `/next` / `$next`) or check from the terminal with `wf next`. When a standalone fix, task, or cycle finishes cleanly with no further active step, delete `.plans/next.md` if present (or move `.plans/next-parked.md` back to `.plans/next.md` if it exists).
- **In-progress bookmarks.** `brainstorm`, `grill`, `quick-fix`, and `security-audit` write `.plans/next.md` as soon as their scope is agreed, with `Last completed: <skill> started (<scope>)`, `Next skill: <skill>`, a `Prompt` that resumes the same work, and the tier's `wf models` output. This shows the task as active on the dev-dashboard and lets `next` resume it after a closed session or a model switch. Before writing it, read any existing `.plans/next.md`. If it names a different `Next skill`, show its `Last completed` and `Prompt` and ask whether to resume that task instead or park it. To park, move it to `.plans/next-parked.md`; if that file already exists, stop and ask. The skill's own handoff later overwrites the bookmark.
- Every model recommendation for a workflow task must show a model and effort for Claude Code, Codex, and Antigravity. Use the full output of `wf models <tier>` for a new recommendation. When reusing a saved hint, pass it to `wf models <tier> --hint "<saved hint>"`. Copy the resolved line into new bookmarks and `Next chat:` blocks. Keep the source plan and its `/plan` setting when resuming an existing task.
- Use `light` for bounded mechanical work with a known check, such as doc sync, backlog lint, dead-code removal, handoff summaries, and focused searches. Use `standard` for scoped single-subsystem implementation, scoped fixes, settled specs, cycle planning, routine review, retrospectives, and `release-promote`. Rate the whole task, including verification. Use `deep` for design grilling, ambiguous cross-service debugging, changes to transaction, concurrency, migration, journal/undo, or permission boundaries, multi-process or restart-state verification, cross-layer PRs touching 3+ subsystems (~12+ files), and broad audits. Set `/plan: Yes` when the user should review an approach before edits begin.
- `~/code/.plans/morning.md` is the cross-repo plan written by the `morning-plan` skill. When you finish a step that came from it, tick that step's box. Do not write a repo-level `.plans/next.md` handoff for those steps; an in-progress bookmark is fine and is removed when the step finishes.
- If a task pauses (usage limit, big context, harness switch), checkpoint state in `.plans/` so the next session can resume from disk without chat history.
