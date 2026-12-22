---
name: brainstorm
description: >-
  Turn a new project idea into a workflow repo ready for its first grill:
  interview about the idea, compare stacks and pick one, run wf init, fill in
  AGENTS.md, docs/architecture.md and a stack ADR, and seed BACKLOG.md with v1
  feature candidates. Use when the user wants to start a new project,
  especially when they have not chosen a stack yet.
---

# Brainstorm (New Project Kickoff)

Use this skill to go from "I have an idea" to a fresh workflow repo whose next
step is `grill`. It is for new projects only. For an existing repo, use
`wf adopt <dir>` instead. If the repo exists and only its architecture is
unsettled, use `grill`.

This skill writes no app code. The first cycle's PR 1 builds the runnable
skeleton (see `cycle-plan`).

## Steps

0. **Find the target.** Ask for the project name and directory (default
   `~/code/<name>`). If the directory holds a fresh `wf init` scaffold
   (`.workflow.toml` exists and `docs/architecture.md` still shows the
   template's `*(...)*` placeholders), keep it and skip `wf init` in Step 4.
   A directory holding only `.git/`, `.gitignore`, and `.plans/` from an
   earlier brainstorm is yours: read `.plans/brainstorm-notes.md` and resume
   from it. If it holds anything else, stop and suggest `wf adopt <dir>`.
   - **Bookmark the brainstorm.** Once the directory is agreed, create it if
     needed, run `git init -b dev` there, write a `.gitignore` containing
     `.plans/` (`wf init` keeps it and adds its own lines), and follow the
     in-progress bookmark rule in the global rules (check for an existing
     bookmark first). Write
     `<dir>/.plans/next.md` with
     `Last completed: brainstorm started (<project name>)`,
     `Next skill: brainstorm`, the full output of `wf models deep`,
     `Plan mode: No`, `Prompt: Use the brainstorm skill to continue
     <project name> in <dir>; answers so far are in .plans/brainstorm-notes.md.`,
     `Read first: .plans/brainstorm-notes.md`, and
     `Waiting on: user answers`. This makes the project show on the
     dev-dashboard. Create nothing else until Step 3.
1. **Interview about the idea.** Ask short rounds of 3–5 questions. Give a
   default answer whenever one is reasonable. Cover:
   - The problem, who uses it, and how often.
   - Where it runs: CLI, local web app, self-hosted server, public web, mobile,
     or desktop.
   - Data: what is stored, how much, whether it must survive restarts, and
     whether it is private.
   - Must-have v1 features (aim for 3–6) and ideas that can wait.
   - Constraints: languages the user wants to use or learn, hosting, offline
     use, cost, and outside APIs.
   - Non-goals.
   Stop interviewing once you can name the v1 features and the runtime
   environment. Detailed feature design belongs in `grill`.
   After each round, append the settled answers to
   `<dir>/.plans/brainstorm-notes.md` so a closed session loses little.
   Record the stack choice there too once Step 2 settles it.
2. **Recommend a stack.** Check which stacks the user already runs by reading
   the `stack` line in `~/code/*/.workflow.toml`. Unless the idea needs
   something else, prefer a stack the user already knows. Present 2–3 options
   in a short table with columns for the option, why it fits, and its main
   cost or risk. Mark one option as recommended. Map the choice to a
   `wf init --stack` template:
   - `python-react`: Python backend with a React frontend.
   - `ts-monorepo`: TypeScript packages that share code (for example
     `frontend/`, `backend/`, `shared/`).
   - `node`: a single Node/TypeScript package.
   - `minimal`: anything else (Go, Rust, a shell tool, and so on). This
     template has no pre-commit config, so note in `AGENTS.md` that PR 1 must
     add one.
3. **Confirm before creating.** Show the directory, project name, stack
   template, chosen frameworks, and manual test target, then wait for the
   user's OK. For the manual test target, `local-dev` means the user tests on
   the machine that runs the app. `testing-branch` means a separate testing
   environment exists.
4. **Create the repo.**
   ```bash
   wf init <dir> --stack <template> --manual-test-target <local-dev|testing-branch>
   ```
   (`git init` already ran in Step 0.)
5. **Fill in the docs.** Write only what was decided. Mark open points
   `TBD (grill)` instead of guessing.
   - `AGENTS.md`: replace the `Stack:` line with the exact frameworks and
     planned directories. Under `# Build, lint, test`, list the commands PR 1
     will create, marked `(added by PR 1 skeleton)`.
   - `docs/architecture.md`: fill in sections 1–4 from the interview.
   - `docs/adr/001-stack.md`: copy `docs/adr/000-template.md`. Record the
     chosen stack, the options you rejected, and why.
   - `docs/glossary.md`: add domain terms that came up in the interview.
   - `docs/roadmap.md`: list the main frameworks in the dependency ledger with
     their licenses, and set `Approved` to `pending (PR 1)`.
6. **Seed the backlog.** Add one `BACKLOG.md` entry per v1 feature:
   `- B-NNN [idea] [high] (YYYY-MM-DD, from brainstorm) <Feature>: <one line>.`
   Add the ideas that can wait as `[idea] [low]` entries. Tell the user the
   priority you gave each entry.
7. **Check and commit.** Run `python3 scripts/spec.py lint`. Run
   `pre-commit install` if `.pre-commit-config.yaml` exists and `pre-commit` is
   installed; otherwise, say it was skipped. Run `wf doctor <dir>`. Then show
   `git status --short` and make the first commit on `dev`:
   `git add -A && git commit -m "chore: initial workflow scaffold"`.
8. **Hand off to `grill`.** Delete `.plans/brainstorm-notes.md` (its content
   now lives in the docs). Overwrite `.plans/next.md` in the new repo (per the
   `next` skill format) with `Next skill: grill`, the full output of
   `wf models deep`, `Plan mode: No`,
   `Read first: docs/architecture.md, docs/adr/001-stack.md, BACKLOG.md`, and
   `Waiting on: none`. Tell the user to open the next chat inside `<dir>`, then
   print:
   ```text
   Next chat: <wf models deep output> | /plan: No
   Use the grill skill on the v1 features in BACKLOG.md (B-001 ... B-00N), foundational ones first. Expected: <wf models deep output> | Plan mode: No
   ```
