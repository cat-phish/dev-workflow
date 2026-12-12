# dev-workflow

Central repo for my development workflow, shared agent rules, portable skills,
project templates, and the `wf` helper CLI.

This repo keeps **Claude Code**, **Codex**, and **Antigravity** aligned on the
same rules and skills while letting new and existing projects adopt the same
documentation and quality checks.

## Workflow overview (Shape Up Cycles)

1. **Shape (`L` / ambiguous `M` work):**
   - **`grill`:** Clarify open decisions before writing specs or code. If you
     don't name features upfront, `grill` checks the backlog and asks what you
     want to shape; if you paste a mixed checklist (for example from Org-mode),
     it sorts out `quick-fix` bugs and parks deferred items in `BACKLOG.md`.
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
     daily-brief follow-ups.
3. **Build & Daily Fixes:**
   - **`pr-implement`:** Start a fresh chat per PR. Branch off `dev`, implement
     with tests, merge locally back into `dev`, and delete the branch.
   - **`quick-fix`:** Fast-track lane for small bugs, CSS tweaks, and
     daily-brief follow-ups without cycle ceremony—reproduce with a failing
     test, apply a minimal fix, commit to `dev`, and stop cleanly (no
     `.plans/cycle-current.md`).
   - **`handoff`:** Checkpoint current state to `.plans/handoff.md` when pausing
     mid-task, clearing context, or switching harnesses.
   - **`wf next` & `next` skill:** Active multi-step stages save their
     `Next chat:` recommendation to `.plans/next.md`. Run `wf next` (or
     `wf next --all`) in a terminal to see which model and `/plan` flag to use
     (0 tokens), or run `next` (`/next` / `$next`) in a fresh chat to recap,
     check/switch model or `/plan`, and resume after
     your OK. Standalone fixes delete `.plans/next.md` when finished.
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
5. **Daily Brief and Brief Plan**
   - **`daily-brief` (or `wf brief --run`):** Runs from `~/code`, inspects only
     projects modified since the last run, and writes a plain-language report to
     `~/code/briefs/docs/YYYY/MM-Month/WNN/YYYY-MM-DD.md`. It records actionable
     findings in `~/code/briefs/docs/open-findings.md`. The scheduled run skips
     model startup when there is no new work to review.
   - **`brief-plan`:** Say `Use the brief-plan skill` from `~/code`. It proposes
     what to handle today and what to backlog. After you approve the split, it
     writes the Today steps and their prompts to `~/code/.plans/morning.md`.
     Use `next` from `~/code` to pick up the first unticked step.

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

| Tier     | Workflow steps                                                     | Claude Code         | Codex                | Antigravity               |
| -------- | ------------------------------------------------------------------ | ------------------- | -------------------- | ------------------------- |
| Light    | `handoff`, `release-promote`, mechanical PRs                       | Haiku 5.5 (Low)     | GPT-6 Luna (High)    | Gemini 4 Hydrogen (Low)   |
| Standard | `spec-author`, `cycle-plan`, `pr-implement`, `quick-fix`, `retro`  | Sonnet 5.5 (Medium) | GPT-6.2 Sol (Medium) | Gemini 4 Neon (Medium)    |
| Deep     | `grill`, `slop-audit`, `security-audit`, risky or unclear PRs      | Opus 5.5 (High)     | GPT-6.2 Astra (High) | Gemini 4 Carbon (High)    |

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
├── global/RULES.md        # Shared rules synced to Claude, Codex, and Antigravity
├── hooks/                 # Claude Code hooks (context-size reminder)
├── skills/                # 12 portable SKILL.md workflows (shared across all 3 harnesses)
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

# Run the end-of-day cross-repo brief (skips if nothing changed since last run)
wf brief --context
wf brief --run --dry-run --min-idle-minutes 45
wf brief --run --harness claude --max-turns 12 --model sonnet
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

`deploy/wf-daily-brief.service` and `deploy/wf-daily-brief.timer` run
`wf brief --run` at **04:00** with a **45-minute idle guard** and a **05:00**
fallback:
- If nothing changed since the last brief, it exits immediately (0 tokens).
- If you edited code within the last 45 minutes, the 04:00 run defers without
  updating `.state.json`, and the 05:00 run picks it up once you stop coding.
- If 04:00 succeeds, 05:00 sees no new changes and exits immediately (0 tokens).

To enable it:

```bash
mkdir -p ~/.config/systemd/user
cp ~/code/dev-workflow/deploy/wf-daily-brief.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now wf-daily-brief.timer
systemctl --user list-timers wf-daily-brief.timer
```

Optional overrides go in `~/.config/wf-daily-brief.env`, for example:

```ini
WF_BRIEF_HARNESS=codex
WF_BRIEF_IDLE_MINUTES=60
WF_BRIEF_MAX_TURNS=12
```

`wf brief --run` uses `--model` first, then `WF_BRIEF_MODEL`. Without an
override, Claude uses `sonnet` and Codex uses its configured model. If you
installed an older copy of the service, [refresh it](docs/README.md#daily-brief-model)
before switching the timer to Codex so it drops the old Sonnet override.
