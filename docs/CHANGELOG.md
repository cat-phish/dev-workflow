# Workflow changes

- `release-promote` now reads optional `[release]` versioning keys from
  `.workflow.toml`: `versioning` (`"semver"` or `"date"`), `version_file`,
  `release_notes`, and `bump_on_testing`. When `bump_on_testing = true`, Mode 1
  (`dev -> testing`) bumps the version and drafts an approved entry in
  `release_notes` for user-visible changes (keeping every earlier entry intact),
  and Mode 2 (`testing -> main`) tags `main` with the version already on the
  merge commit so multiple `testing` pushes never lose notes when merged to
  `main`.

- New `wf batch` command and `pr-batch` skill: run a cycle's open PRs unattended,
  by day or overnight. Each PR gets its own fresh Claude Code or Codex session. The runner checks
  that the PR is merged into `dev` with a clean tree, and can run a test command
  after each one. It stops when a PR can't be finished in 3 sessions, when an
  agent writes a question to `.plans/batch/BLOCKED.md`, or when the disk is
  nearly full. It never pushes.
  Claude Code or Codex can run the PRs (`--harness`). With `--audit` it ends with a
  `slop-audit` by another provider, or by the ones you name, such as
  `--audit codex,antigravity`. Antigravity can audit but not run PRs yet. Example:
  `wf batch --until 20 --audit --check "npm run lint && npm test"`. The skill
  settles open questions before the run and goes through the report afterwards.

- `release-promote` has a new **Hotfix to `main`** section for an urgent bug
  that cannot wait for the next release. It runs only when you ask and does
  not change the repo's setup. The agent branches `hotfix/<slug>` from `main`,
  fixes the bug with a regression test, merges it into `main` with a patch tag
  (for example `v0.1.0` -> `v0.1.1`), then merges `main` back into `dev`. With
  a testing branch, it also adds a check to the checklist's "already on
  `main`" section.

- `docs/testing-checklist.md` has two new markers. `- [~] … — waived:
  <reason>` means you chose not to test an item; it no longer blocks a
  `testing -> main` release, and `release-promote` lists waived items
  separately when it shows what ships. `- [!] … — failed: <what happened>
  (B-NNN)` means the item failed; it blocks the release like an unticked item.
  When the fix reaches `testing`, the item goes back to `- [ ]` with its commit
  range extended to the fix commit, so a release cannot include the feature
  without its fix. `quick-fix` reopens the failed item instead of adding a new
  one.

- `wf brief --run` now treats a run as successful when the brief file was
  written and `wf brief --mark-done` already ran, even if the harness exits
  with an error afterward (for example `Error: Reached max turns` on its
  closing reply). Before, it appended a wrong "Run Error" section to the
  finished brief and failed the systemd unit. The default turn cap
  (`WF_BRIEF_MAX_TURNS`) rises from 25 to 40, and the brief prompt and
  `daily-brief` skill now ask the agent to batch read-only checks and keep the
  last turns for writing and `--mark-done`. Refresh the installed unit with
  `cp deploy/wf-daily-brief.service ~/.config/systemd/user/` and
  `systemctl --user daemon-reload`.

- `pr-implement` now sets a finished PR's status to plain `done`, never
  `done (<commit>)`, so every cycle file uses the same four status values.
- `wf completion zsh` prints a zsh tab-completion function for `wf`
  subcommands and flags. Load it after `compinit` with
  `source <(wf completion zsh)`.
- When a step needs plan mode, its pasted prompt now starts with `/plan `.
  Claude Code, Codex (0.94+), and Antigravity all switch to plan mode from it,
  so you no longer have to turn it on by hand. `wf next` adds the prefix too.
- `loc_ratchet.py` reads `[ratchet] exempt` for files allowed to stay large.
  This repo exempts `scripts/wf.py`.

- Pasted prompts now check the model. Every `Next chat:` prompt (and the
  `Prompt:` line from `wf next`) ends with
  `Expected: <wf models line> | Plan mode: Yes/No`. A new rule in
  `global/RULES.md` tells the agent that receives the prompt to compare this
  with its own model, effort, and plan mode before doing anything, and to ask
  you to confirm when they differ. With `Plan mode: Yes`, the agent asks you
  to turn plan mode on, or shows a plan and waits for approval before editing.

- In-progress bookmarks: `brainstorm`, `quick-fix`, and `security-audit` now
  write `.plans/next.md` as soon as their scope is agreed (like `grill`), so
  the dev-dashboard shows them as active and `next` can resume them after a
  closed session or a model switch. Before writing it, each skill checks for
  an existing bookmark naming another task and asks whether to resume it or
  park it in `.plans/next-parked.md`; the parked bookmark returns when the
  current task finishes. `brainstorm` now creates the project folder, runs
  `git init`, and writes a `.gitignore` with `.plans/` at Step 0, and saves interview answers to
  `.plans/brainstorm-notes.md` after each round.

- `grill` now writes `.plans/next.md` (`Next skill: grill`,
  `Waiting on: user answers`) as soon as the grill queue is agreed. The
  dev-dashboard shows the project as grilling instead of idle, and `next`
  resumes an unfinished grill, skipping features already in
  `.plans/grill-notes.md`.

- Upgraded `wf brief --run` to default to Claude `opus` at `high` effort
  (`--effort` / `WF_BRIEF_EFFORT`) with a 15-minute timeout, passing `--effort`
  to Claude Code (and `-c model_reasoning_effort=...` to Codex when set),
  reporting model and effort in dry-run output, failure notices, and the brief
  header. Expanded `daily-brief` to run a lightweight read-only diff audit
  within a 16-file / 200-line cap, focusing on standalone commits outside a
  cycle audit.

- Updated `wf models` tiers for stronger capability and cross-harness parity
  (`light`: `Sonnet 5.5 (Low)` / `GPT-6.2 Sol (Low)` / `Gemini 4 Hydrogen (Medium)`,
  `standard`: `Opus 5.5 (Medium)` / `GPT-6.3 Astra (Medium)` / `Gemini 4 Neon (High)`,
  `deep`: `Opus 5.5 (High)` / `GPT-6.3 Astra (High)` / `Gemini 4 Carbon (High)`).
  Tightened tier rules in `global/RULES.md` and `cycle-plan` so multi-process or
  restart-state work, migrations/journal/undo, and 3+-subsystem (~12+ file) PRs
  default to `deep`, and bumped `release-promote` from `light` to `standard`.

- New `brainstorm` skill for starting a project when the stack is not chosen
  yet. It interviews you about the idea, recommends a stack (preferring ones
  already used under `~/code`), runs `wf init` after you approve, fills in
  `AGENTS.md`, `docs/architecture.md` and `docs/adr/001-stack.md`, seeds
  `BACKLOG.md` with v1 features, makes the first commit, and hands off to
  `grill`. `grill` now spots an unfilled `docs/architecture.md`: it sends you
  to `brainstorm` when no stack is chosen, or grills the architecture first
  when one is. `cycle-plan` makes PR 1 of a project with no app code a walking
  skeleton. `wf init` prints the full path to the first grill (first commit,
  `wf doctor`, `grill`), and `wf next` treats `brainstorm` as a deep-tier step.

- Parked quick fixes are tracked in the backlog. An entry whose summary starts
  with `Quick fix:` fits the `quick-fix` lane. `grill` parks quick fixes it
  finds mid-session right away and lists them at wrap-up. `cycle-plan` asks
  which open `Quick fix:` entries join the cycle and puts them in PR 1 (or in
  a feature PR that touches the same files); `pr-implement` handles that PR
  without a spec. Run `quick-fix` sooner only for fixes that get in the way of
  daily use. `next` shows open `Quick fix:` entries in every recap, and the
  fix moves the entry to **Done** when it lands.

- Backlog entries take an optional priority tag after the type tag:
  `- B-012 [bug] [high] (2026-12-18, from session) Summary.` Allowed values are
  `high`, `medium` and `low`; an entry without one counts as `medium`. Agents
  now give every new entry a priority (`medium` unless there is a reason) and
  say which one they picked. `spec.py lint` rejects other values, and
  `spec.py backlog --priority high` filters by it. `morning-plan` suggests a
  priority for each backlog item, and `cycle-plan`, `grill` and `next` look at
  `[high]` entries first. Each repo's `scripts/spec.py` copy differs, so
  port the priority change into it by hand; `wf update --force` would replace
  the whole file and drop local checks such as rifferr's roadmap lint.

- Renamed the `brief-plan` skill back to `morning-plan`. "brief plan" and
  "morning plan" both still trigger it.

- `wf brief --run` now accepts `--max-idle-days` (`WF_BRIEF_MAX_IDLE_DAYS`,
  set to `3` in `deploy/wf-daily-brief.service`). When every changed repo's
  latest commit, dirty file, and `.plans/` edit is older than that cutoff, the
  scheduled run exits before starting the model (0 tokens) and leaves
  `briefs/.state.json` untouched until a repo is active again. Also preserved
  leading spaces from `git status --porcelain` so an unstaged modified file on
  the first status line is checked by the idle guards. Refresh the installed
  systemd service file to enable the 3-day cap.
- Renamed `morning-plan` to `brief-plan`. Approved Today items move from the
  inbox into the plan. The scheduled brief skips triage-only backlog commits
  and leaves task prompts to the planning skill.
- `morning-plan` now suggests which findings to do today and which to backlog,
  waits for your overrides, and only plans steps for today's items.
- `wf brief --run` now allows 25 turns instead of 15, and it can edit an
  existing brief. Writes and edits are limited to `~/code/briefs/docs/`. The
  `git -C` allow rules now name each changed repo, so extra git options such as
  `-c` cannot slip in before the subcommand. Refresh the installed service file
  to pick up the new turn limit.
- New `morning-plan` skill turns the latest daily brief into
  `~/code/.plans/morning.md`: one step per fix, each with a skill, model tier,
  and paste-ready prompt. `next` offers its first unticked step when run from
  `~/code`.
- `loc_ratchet.py` now counts `.mjs` and `.cjs` files.
- `slop-audit` writes deferred items as `- B-NNN [debt] (date, from slop-audit)`
  lines that pass `spec.py lint`, instead of `- [ ]` checkboxes.
- `spec.py` reads lettered and annotated behavior IDs (`API-1a`, `API-2 (added
  ...)`), and `lint` now catches wrong overview links, milestone mismatches, and
  duplicate behavior IDs or prefixes.
- New opt-in settings in `.workflow.toml`: `[specs] strict = true` enforces
  section names and order, requires behaviors once a spec is Approved, and
  requires ticked tasks once Implemented. `[specs] milestones` limits the allowed
  milestone values. `[ratchet] generated` lists generated files to skip.
- `loc_ratchet.py` reads `[ratchet] max_lines` and skips `.claude/`.
- The backlog now defaults to `BACKLOG.md` in the project root, so it is easy to
  find in agent-docs-viewer. `wf adopt` still keeps an existing `docs/backlog.md`
  if there is no root file.
- `wf brief` runs only where `~/.config/wf-brief-enabled` exists, and only reads
  repos with a `.workflow.toml` file.
- Workflow-only rules in `global/RULES.md` now apply only to repos with a
  `.workflow.toml` file. Added that file to this repo so the rules still apply
  here.
- `wf init` and `wf adopt` ask where manual release testing happens when they
  create `.workflow.toml` in a terminal. Scripts can pass `--manual-test-target
  local-dev` or `--manual-test-target testing-branch`. Without a selection,
  release promotion uses branch detection.
- Release promotion reads the repo's manual test target from `.workflow.toml`.
  A repo tested from `dev` on its own machine can use `local-dev` even when it
  has a `testing` branch.
- Retired the Claude Code transcript-size reminder. Existing hook links run
  silently, and `wf sync-global` removes the old entry from Claude settings.
- Model recommendations now account for verification across processes or
  restarts. The implementation skill continues independent checks while a
  sandbox-blocked Git write goes through the harness's approval path.
- Implementation and handoff skills now resolve older model hints before
  writing a bookmark or suggesting a new chat, including when invoked directly.
- `wf next` and the `next` skill now show choices for Claude Code, Codex, and
  Antigravity when an older bookmark or handoff lists fewer choices. The saved
  preference is still shown.
