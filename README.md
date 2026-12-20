# dev-workflow

Central repo for my development workflow, shared agent rules, portable skills,
project templates, and the `wf` helper CLI.

This repo keeps **Claude Code**, **Codex**, and **Antigravity** aligned on the
same rules and skills while letting new and existing projects adopt the same
documentation and quality checks.

## Workflow overview (Shape Up Cycles)

0. **Start a new project (once):**
   - **Stack already chosen:** run `wf init ~/code/my-app --stack <template>`,
     then follow the steps it prints: `git init -b dev`, fill in `AGENTS.md`
     and `docs/architecture.md`, install pre-commit, make the first commit,
     and run `wf doctor`.
   - **Stack not chosen yet:** say `Use the brainstorm skill` from `~/code`.
     It interviews you about the idea, compares 2–3 stacks against the ones
     you already use, and runs `wf init` once you approve. It then fills in
     `AGENTS.md`, `docs/architecture.md` and `docs/adr/001-stack.md`, adds
     your v1 features to `BACKLOG.md`, makes the first commit, and saves a
     `grill` prompt to `.plans/next.md`. It writes no app code.
   - In the first cycle, `cycle-plan` makes PR 1 a walking skeleton: the app
     starts, one smoke test passes, and the build/lint/test commands in
     `AGENTS.md` work. Feature PRs follow.
1. **Shape (`L` / ambiguous `M` work):**
   - **`grill`:** Clarify open decisions before writing specs or code. If you
     don't name features upfront, `grill` checks the backlog (`[high]` entries
     first) and asks what you want to shape; if you paste a mixed checklist
     (for example from Org-mode), it sorts out `quick-fix` bugs and parks
     deferred items in `BACKLOG.md`. Quick fixes that come up during a grill
     are parked right away as `Quick fix:` backlog entries and listed at the
     end, so the grill never turns into coding.
     You can grill a handful of features sequentially in one
     chat—each settled feature is saved to `.plans/grill-notes.md` (with agreed
     terms in `docs/glossary.md` and hard-to-reverse choices in `docs/adr/`).
   - **`spec-author`:** In a fresh chat, reads `.plans/grill-notes.md` and
     drafts/amends one structured spec per feature under `docs/specs/` (with
     numbered behavior IDs, acceptance checks, and `scripts/spec.py lint`),
     cleans up `.plans/grill-notes.md`, and waits for you to review and mark
     the specs `Approved`.
2. **Plan (only when starting a cycle):**
   - **`cycle-plan`:** Break approved specs into 3–8 small vertical PRs (local
     scoped slices, not GitHub Pull Requests) inside `.plans/cycle-current.md`.
     Only run when explicitly starting a cycle—never after standalone fixes or
     daily-brief follow-ups. It also asks which parked `Quick fix:` backlog
     entries join the cycle and puts them in PR 1 (or in a feature PR that
     touches the same files). Fixes that get in the way of daily use don't
     wait for a cycle: run `quick-fix` on them right away.
3. **Build & Daily Fixes:**
   - **`pr-implement`:** Start a fresh chat per PR. Branch off `dev`, implement
     with tests, merge locally back into `dev`, and delete the branch.
   - **`quick-fix`:** Fast-track lane for small bugs, CSS tweaks, and
     daily-brief follow-ups without cycle ceremony—reproduce with a failing
     test, apply a minimal fix, commit to `dev`, and stop cleanly (no
     `.plans/cycle-current.md`). When the fix came from a backlog entry, it
     moves that entry to **Done**.
   - **`handoff`:** Checkpoint current state to `.plans/handoff.md` when pausing
     mid-task, clearing context, or switching harnesses.
   - **`wf next` & `next` skill:** Active multi-step stages save their
     `Next chat:` recommendation to `.plans/next.md`. Run `wf next` (or
     `wf next --all`) in a terminal to see which model and `/plan` flag to use
     (0 tokens), or run `next` (`/next` / `$next`) in a fresh chat to recap,
     check/switch model or `/plan`, and resume after
     your OK. Standalone fixes delete `.plans/next.md` when finished. The
     `next` recap also lists open `Quick fix:` backlog entries (`[high]`
     first) so parked fixes are not forgotten.
   - **Backlog:** Each repo's `BACKLOG.md` holds one line per item:
     `- B-012 [bug] [high] (2026-12-18, from grill) Quick fix: Summary.` The
     type tag is `idea`, `bug`, `debt` or `question`. The priority tag
     (`high`, `medium` or `low`) is optional and counts as `medium` when
     missing; agents suggest one for every new entry. A summary that starts
     with `Quick fix:` marks a small fix for the `quick-fix` lane. List them
     with `python3 scripts/spec.py backlog --priority high`.
4. **Cooldown (once at cycle end):**
   - **`slop-audit`:** Review the full cycle diff (`<base>..HEAD`) for
     duplication, regressions, weak tests, and doc drift; fix high-priority
     findings via `quick-fix`.
   - **`security-audit`:** Optional defensive review of a trust boundary or fix
     diff (keeps unfixed findings in gitignored `.plans/security/`).
   - **`retro`:** Turn recurring agent friction or mistakes into automated
     checks first, skill updates second, and rules last.
   - **`release-promote`:** Run local manual smoke tests, update
     `docs/testing-checklist.md`, and promote `dev -> testing`. This closes the
     cycle. Repos without a `testing` branch promote `dev -> main` instead.

   **Releasing to `main` (whenever you choose):** Test on `testing` for as long
   as you like, across several cycles, and tick items in
   `docs/testing-checklist.md` as they pass. When you want a release, ask
   `release-promote` to promote `testing -> main`. It releases everything before
   the oldest unticked item.
5. **Daily Brief and Morning Plan**
   - **`daily-brief` (or `wf brief --run`):** Runs from `~/code` on machines
     with `~/.config/wf-brief-enabled`, inspects only workflow repos
     (`.workflow.toml`) modified since the last run, writes a plain-language
     report to `~/code/briefs/docs/YYYY/MM-Month/WNN/YYYY-MM-DD.md`, and updates
     the triage inbox at `~/code/briefs/docs/open-findings.md` (leaving task
     prompts to `morning-plan`). The scheduled run skips model startup (0 tokens)
     when there is no new work, when the only new commits are `morning-plan`
     backlog-triage commits, while you are actively coding, or after 3 days of
     repo inactivity (`--max-idle-days 3`).
   - **`morning-plan`:** Say `Use the morning-plan skill` from `~/code`. It sorts
     inbox findings and unfinished plan steps into **Today** and **Backlog**
     lists and waits for your approval or overrides. Approved backlog items are
     committed to each repo's `BACKLOG.md`, Today steps and their prompts are
     written to `~/code/.plans/morning.md` (archiving an earlier day's plan to
     `~/code/.plans/archive/`), and triaged items leave `open-findings.md`
     (with intentional behavior recorded under `## Accepted behavior (do not
     re-raise)`). Use `next` from `~/code` to pick up the first unticked step.

## Model & Reasoning Guide

Run `wf models` for the current model and reasoning effort recommendations for
Claude Code, Codex, and Antigravity.

- **Light** fits mechanical cleanup, handoff summaries, and focused searches.
- **Standard** fits routine implementation, scoped fixes, settled specs, cycle
  planning, routine reviews, and retrospectives.
- **Deep** fits design grilling, cross-service bugs with an unclear cause,
  changes to transaction or permission boundaries, and broad audits.

Rough starting points for each workflow step. Raise the tier when the task is
riskier than usual.

| Tier     | Workflow steps                                                              | Claude Code         | Codex                | Antigravity             |
| -------- | --------------------------------------------------------------------------- | ------------------- | -------------------- | ----------------------- |
| Light    | `handoff`, `release-promote`, mechanical PRs                                | Haiku 5.5 (Low)     | GPT-6 Luna (High)    | Gemini 4 Hydrogen (Low) |
| Standard | `spec-author`, `cycle-plan`, `pr-implement`, `quick-fix`, `retro`           | Sonnet 5.5 (Medium) | GPT-6.2 Sol (Medium) | Gemini 4 Neon (Medium)  |
| Deep     | `brainstorm`, `grill`, `slop-audit`, `security-audit`, risky or unclear PRs | Opus 5.5 (High)     | GPT-6.2 Astra (High) | Gemini 4 Carbon (High)  |

For `slop-audit`, prefer a model from a different family than the one that wrote
the code.

Use Plan mode when you want to review the approach before edits begin.
`wf next` shows the saved model hint and Plan mode recommendation when available.
See the [workflow model guide](docs/README.md) for details.

## Which repos use the workflow

A repo uses the workflow only if it has a `.workflow.toml` file in its root.
`wf init` and `wf adopt` create that file.

`global/RULES.md` is loaded in every project, so it has two parts:

- **Part 1, every project:** commit attribution, not editing the root README or
  changelog, writing style, voice dictation, and short replies.
- **Part 2, workflow repos only:** `dev` branching, `docs/` drafts, cycles,
  `.plans/` files, and model hints.

In a repo without `.workflow.toml` (for example, a Nix config), agents are told
to ignore Part 2 and to use workflow skills only when you ask for one by name.
This is an instruction to the agent, not something `wf` enforces. To opt a repo
out, delete its `.workflow.toml`.

## Layout

```text
dev-workflow/
├── deploy/                # systemd user service and timer for nightly briefs
├── global/RULES.md        # Shared rules synced to Claude, Codex, and Antigravity
├── hooks/                 # Claude Code hooks (context-size reminder)
├── skills/                # 14 portable SKILL.md workflows (shared across all 3 harnesses)
├── scripts/
│   ├── wf.py              # CLI: sync-global, init, adopt, doctor, update, models, next, brief
│   ├── spec.py            # Configurable spec and backlog linter/reader
│   └── loc_ratchet.py     # Flags newly grown source files over a line-count cap
├── templates/
│   ├── base/              # Shared docs/, AGENTS.md, CONTRIBUTING.md, hooks
│   └── stacks/            # Stack-specific pre-commit configs
└── tests/                 # Unit tests for wf CLI, harness defaults, and doctor checks
```

## Quick start

Put `wf` on your PATH (for example, symlink `scripts/wf.py` to `~/.local/bin/wf`
and run `chmod +x scripts/wf.py`), then:

```bash
# Preview global harness sync (Claude, Codex, Antigravity)
wf sync-global --dry-run

# Apply global sync (rules, skills, Claude hook, Codex & Antigravity defaults)
wf sync-global

# Check global sync and a project's parity status
wf doctor ~/code/rifferr

# Initialize a brand-new project
wf init ~/code/my-app --stack python-react

# Fold an existing repo into the workflow (non-destructive)
wf adopt ~/code/barista-assistant

# Look up model recommendations and check what is next before opening a chat
wf models
wf next
wf next --all

# Enable and run the end-of-day cross-repo brief (skips if nothing changed)
mkdir -p ~/.config && touch ~/.config/wf-brief-enabled
wf brief --context
wf brief --run --dry-run --min-idle-minutes 45 --max-idle-days 3
wf brief --run --harness claude --max-turns 25 --model sonnet
```

## Harness Defaults & Guardrails

`wf sync-global` keeps global rules, skills, and safe-autonomy defaults aligned
across all three harnesses (without overwriting intentional custom overrides),
and `wf doctor` verifies them:

- **Claude Code (`~/.claude/settings.json`):** Registers the Stop context-nudge
  hook and checks that global `autoMode.environment` is not locked to a single
  repo (`wf doctor <repo>` also flags inert project-level `autoMode` blocks,
  which Claude Code ignores).
- **Codex (`~/.codex/config.toml`):** Sets `approval_policy = "on-request"` and
  `approvals_reviewer = "auto_review"` at the root level so sandbox-boundary
  requests route through Codex's Auto-review agent.
- **Antigravity CLI (`~/.gemini/antigravity-cli/settings.json`):** Sets
  `agentMode = "auto"`, `enableTerminalSandbox = true`,
  `toolPermission = "proceed-in-sandbox"`, `allowNonWorkspaceAccess = false`,
  and global `permissions.deny` guardrails (`rm -rf`, `sudo`, force-push, and
  credential paths `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.git-credentials`).

## Third-Party Plugins (Ponytail & Caveman)

On a fresh machine, install the native plugins once, then run `wf sync-global`
to bridge their skills into Antigravity (all 6 Ponytail skills + core `caveman`)
and Codex (core `caveman` only, avoiding overlapping Caveman workflow skills):

```bash
# Claude Code (user-global)
claude plugin marketplace add DietrichGebert/ponytail
claude plugin install ponytail@ponytail --scope user
claude plugin marketplace add juliusbrussee/caveman
claude plugin install caveman@caveman --scope user

# Codex (native Ponytail plugin; then open /hooks in Codex to trust its hooks)
codex plugin marketplace add DietrichGebert/ponytail
codex plugin add ponytail@ponytail

# Bridge skills into Antigravity & Codex (also re-run after plugin updates)
wf sync-global
```

`wf doctor` checks that both plugins are installed and that bridged symlinks
still point to the latest cached plugin versions.

## Scheduled Nightly Brief (systemd user timer)

`wf brief` runs only on machines where `~/.config/wf-brief-enabled` exists and
reads only repos under `~/code` that have a `.workflow.toml` file.

`deploy/wf-daily-brief.service` and `deploy/wf-daily-brief.timer` run
`wf brief --run` at **04:00** with a **05:00** fallback, a **45-minute
active-coding guard** (`WF_BRIEF_IDLE_MINUTES=45`), a **3-day inactivity cap**
(`WF_BRIEF_MAX_IDLE_DAYS=3`), and a **25-turn limit** (`WF_BRIEF_MAX_TURNS=25`):
- **No changes or triage-only commits:** If nothing changed since the last
  brief—or the only new commits in a repo are `morning-plan` backlog-triage
  commits (`docs: add backlog items from brief plan`) with no dirty files or
  `.plans/` edits—it exits immediately (0 tokens).
- **Active-coding guard (`--min-idle-minutes 45`):** If any changed repo has a
  commit, dirty file, or `.plans/` edit within the last 45 minutes, the 04:00
  run defers without updating `~/code/briefs/.state.json`, and the 05:00 run
  picks it up once you stop coding. If 04:00 succeeds, 05:00 sees no new
  changes and exits immediately (0 tokens).
- **Max-idle cap (`--max-idle-days 3`):** If every changed repo's latest
  commit, dirty file, and `.plans/` edit is older than 3 days, the scheduled
  run skips model startup (0 tokens) and leaves `~/code/briefs/.state.json`
  untouched so pending changes stay queued until you edit or commit in a repo
  again. Manual `wf brief --run` calls default `--max-idle-days` to `0`
  (disabled) unless `WF_BRIEF_MAX_IDLE_DAYS` is set in your shell.
- **Headless permissions:** Headless Claude runs may only write or edit files
  under `~/code/briefs/docs/` (the dated report and `open-findings.md`), and
  their read-only `git -C` allow rules (`diff`, `show`, `log`, `status`) name
  each changed repo explicitly so extra git flags like `-c` cannot slip in
  before the subcommand.

To enable it on the machine that should produce briefs:

```bash
mkdir -p ~/.config ~/.config/systemd/user
touch ~/.config/wf-brief-enabled
cp ~/code/dev-workflow/deploy/wf-daily-brief.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now wf-daily-brief.timer
systemctl --user list-timers wf-daily-brief.timer
```

Optional overrides go in `~/.config/wf-daily-brief.env`, for example:

```ini
WF_BRIEF_HARNESS=codex
WF_BRIEF_IDLE_MINUTES=60
WF_BRIEF_MAX_IDLE_DAYS=5
WF_BRIEF_MAX_TURNS=30
```

`wf brief --run` uses `--model` first, then `WF_BRIEF_MODEL`. Without an
override, Claude uses `sonnet` and Codex uses its configured model. If you
installed an older copy of the service, [refresh it and reload systemd](docs/README.md#daily-brief-model)
to pick up `WF_BRIEF_MAX_IDLE_DAYS=3`, `WF_BRIEF_MAX_TURNS=25`, and the removal
of the old Sonnet override before switching the timer to Codex.
