# dev-workflow

Central repo for my development workflow, shared agent rules, portable skills,
project templates, and the `wf` helper CLI.

This repo keeps **Claude Code**, **Codex**, and **Antigravity** aligned on the
same rules and skills while letting new and existing projects adopt the same
documentation and quality checks.

## Workflow overview (Shape Up Cycles)

1. **Shape (`L` / ambiguous `M` work):** Run `grill` to clarify open
   decisions and record terms in `docs/glossary.md` and hard-to-reverse choices
   in `docs/adr/`. Turn the result into a spec with `spec-author` and approve it.
2. **Plan:** Run `cycle-plan` to break approved specs into small vertical PRs
   (local scoped slices, not GitHub Pull Requests) inside
   `.plans/cycle-current.md`.
3. **Build:** Start a fresh chat per PR. Branch off `dev`, run `pr-implement`,
   merge locally back into `dev`, and delete the branch. Use `quick-fix` for
   small daily bugs and `handoff` when switching harnesses or clearing context.
   Every stage saves its `Next chat:` recommendation to `.plans/next.md`; run
   `wf next` in a terminal to see which model/`/plan` to open, or run the
   `continue` skill in a fresh chat to recap where you left off and pick up
   after your OK.
4. **Cooldown (once at cycle end):** Run `slop-audit` on the whole cycle diff,
   fix high-priority issues, run `retro` to convert friction into automated
   checks, and promote `dev -> testing -> main` with `release-promote`.
5. **End-of-day brief:** Run `daily-brief` (or `wf brief --run`) from `~/code`.
   It only inspects projects modified since the last run and writes a short
   report to `~/code/briefs/docs/YYYY/MM-Month/WNN/YYYY-MM-DD.md`.

## Model & Reasoning Guide

Spend your strongest model on short, high-leverage chats (`grill`, hard PRs,
and `slop-audit`), and step down for routine implementation and mechanical work:

| Stage / Skill | Recommended Model & Effort | `/plan` | Notes |
|---|---|---|---|
| **`grill`** | **Opus (High)** *(alt: Gemini Carbon High)* | No | Short chat, highest leverage—catches boundary mistakes before code exists |
| **`spec-author`** | **Sonnet (High)** *(Opus High for tricky security/concurrency)* | No | Crisp behavior IDs, interfaces, and acceptance checks |
| **`cycle-plan`** | **Sonnet (High)** or **Gemini Neon (Medium/High)** | No | Slices approved specs into vertical PRs with model hints |
| **`pr-implement`** *(hard/risky)* | **Opus (High)** *(alt: Gemini Carbon High for backend/SQL/async)* | **Yes** | Concurrency, transactions, security boundaries, multi-file refactors |
| **`pr-implement`** *(normal)* | **Sonnet (High)** or **Gemini Neon (Medium/High)** | No | Standard API + React/TS features and scoped bug fixes |
| **`pr-implement`** *(cleanup)* | **GPT / Codex (Medium)** or **Gemini Hydrogen / lightweight** | No | Dead-code removal, test dedup, mechanical refactors, doc/spec sync |
| **`quick-fix`** | **Sonnet (Medium/High)** or **GPT / Codex (Medium)** | No | Fast root-cause + test + minimal fix (lighter tier for 1-liners) |
| **`slop-audit`** | **Opus (High)** or **Gemini Carbon (High)** | No | Prefer a different model family than the one that wrote most of the cycle's PRs |
| **`retro`** | **Sonnet (Medium)** | No | Turns recurring friction into automated checks and skill updates |
| **`release-promote` / `handoff` / `daily-brief`** | **Sonnet (Low/Medium)** or **Gemini Hydrogen / lightweight** | No | Mechanical git, checklist, and summary tasks |

## Layout

```text
dev-workflow/
├── global/RULES.md        # Shared rules synced to Claude, Codex, and Antigravity
├── hooks/                 # Claude Code hooks (context-size reminder)
├── skills/                # 12 portable SKILL.md workflows (shared across all 3 harnesses)
├── scripts/
│   ├── wf.py              # CLI: sync-global, init, adopt, doctor, update, next, brief
│   ├── spec.py            # Configurable spec and backlog linter/reader
│   └── loc_ratchet.py     # Flags newly grown source files over a line-count cap
└── templates/
    ├── base/              # Shared docs/, AGENTS.md, CONTRIBUTING.md, hooks
    └── stacks/            # Stack-specific pre-commit configs
```

## Quick start

Put `wf` on your PATH (for example, symlink `scripts/wf.py` to `~/.local/bin/wf`
and run `chmod +x scripts/wf.py`), then:

```bash
# Preview global harness sync (Claude, Codex, Antigravity)
wf sync-global --dry-run

# Apply global sync (rules, skills, Claude context-nudge hook)
wf sync-global

# Check global sync and a project's parity status
wf doctor ~/code/rifferr

# Initialize a brand-new project
wf init ~/code/my-app --stack python-react

# Fold an existing repo into the workflow (non-destructive)
wf adopt ~/code/barista-assistant

# Check what is next (and which model / /plan to pick) before opening a chat (0 tokens)
wf next
wf next --all

# Run the end-of-day cross-repo brief (skips if nothing changed since last run)
wf brief --context
wf brief --run --dry-run --min-idle-minutes 45
wf brief --run --harness claude --max-turns 12 --model sonnet
```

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
