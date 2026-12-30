# Workflow model guide

Run `wf models` to see the current recommendations for Claude Code, Codex, and
Antigravity. Run `wf models standard` to get a single line for a model hint in a
cycle plan or handoff. From a checkout, you can also run
`python3 scripts/wf.py models`.

- **Light** fits bounded work with a known check, such as mechanical edits,
  handoff summaries, and targeted read-only searches.
- **Standard** fits normal implementation, scoped fixes, settled specs, cycle
  planning, routine review, retrospectives, and verification that coordinates
  multiple processes or preserves state across restarts.
- **Deep** fits design grilling, cross-service debugging with an unclear cause,
  changes to transaction or permission boundaries, and broad cycle audits.

Use the model and effort listed for your harness. For a risky change, use Plan
mode when you want to review the approach before editing starts.
`wf next` displays the saved hint and adds options for all three harnesses when
the hint is incomplete. If the cycle has no saved bookmark or handoff, it can
also recommend a model for the next audit or retrospective.

When a skill reuses a saved hint, it can run `wf models <tier> --hint "<saved hint>"`
to get the same three choices for a new bookmark or handoff. A hint with all
three choices passes through as written. For an older hint, the model family
guides the selection and the supplied tier is the fallback. Keep Plan mode
from the source task in its own field.

A browser check that restarts a service and then relaunches the browser with the
same profile is Standard work even if the resulting commit only records the
result. If the sandbox blocks a Git write, use the harness's approval path for
that command and keep running independent checks where possible.

## Where the daily brief runs

`wf brief` does nothing unless `~/.config/wf-brief-enabled` exists. Create it only
on the machine that should produce briefs:

```sh
mkdir -p ~/.config && touch ~/.config/wf-brief-enabled
```

The brief only reads repos under `~/code` that have a `.workflow.toml` file.

## Daily brief model

`wf brief --run` uses `--model` first, then `WF_BRIEF_MODEL`. Without an
override, a Claude run uses the `sonnet` alias and a Codex run uses its configured
model. Add `--dry-run` to see which selection would be used when a brief is due.

If you installed the systemd service by copying it, run these commands from
the repository root to refresh it and reload systemd.

```sh
cp deploy/wf-daily-brief.service ~/.config/systemd/user/wf-daily-brief.service
systemctl --user daemon-reload
```

The refreshed service drops the old service-wide Sonnet override, which could
otherwise be passed to Codex, raises `WF_BRIEF_MAX_TURNS` to `40` to give
headroom for reading diffs and updating `~/code/briefs/docs/open-findings.md`,
and sets `WF_BRIEF_MAX_IDLE_DAYS=3` (`--max-idle-days 3`). With that setting,
the scheduled check still runs every day, but it exits before starting a model
(0 tokens) whenever no changed repo has been touched in more than 3 days, while
keeping `~/code/briefs/.state.json` intact so pending work is picked up once you
edit or commit again. Manual `wf brief --run` calls default `--max-idle-days` to
`0` unless `WF_BRIEF_MAX_IDLE_DAYS` is set in your shell.
The headless Claude run may only write or edit files under `~/code/briefs/docs/`,
and its `git -C` rules name each changed repo (for example
`git -C rifferr diff *`) instead of matching any text before the subcommand.
Keep deliberate model overrides in `~/.config/wf-daily-brief.env` and choose a
model supported by the configured harness.

## Open debrief findings

`wf brief --init` and `wf brief --context` maintain a short-lived triage inbox
at `~/code/briefs/docs/open-findings.md` (capped at ~20 items / ~80 lines).
Each nightly brief updates it for changed repos only—removing fixed items,
leaving untouched repos alone, and flagging items older than 14 days so they
can be promoted to a repo's `BACKLOG.md` or dropped.

The scheduled brief skips model startup if the only commits in a repo are
backlog entries added by brief triage and there is no other recent activity.
The model uses the inbox for carry-over. Earlier briefs stay available as
history, and task prompts are written only during triage.

## Morning plan

After the daily brief runs, open a chat in `~/code` and say `Use the
morning-plan skill`. It sorts inbox findings and unfinished steps into Today and Backlog
list. Reply `ok`, or say which numbers to move or drop. Backlog items go to each
repo's `BACKLOG.md`. It then writes `~/code/.plans/morning.md` with one numbered
step per Today item. Run each step in its own chat by pasting its prompt, or say `Use the
next skill` from `~/code` to pick the first unticked step. Approved Today items
leave the inbox once their steps are saved. A previous day's plan is moved to
`~/code/.plans/archive/` when its replacement is saved.

Findings you want kept as they are go under `## Accepted behavior (do not
re-raise)` in `~/code/briefs/docs/open-findings.md`.

## Batch runs

`wf batch` runs the open PRs in `.plans/cycle-current.md` one after another,
each in a fresh Claude Code or Codex session that approves its own safe steps. It works by day or overnight. Say `Use the pr-batch
skill` to prepare one: it asks the open questions first, so they don't stop the run.

| Option | What it does |
| --- | --- |
| `--until N` | Stop after PR N. Without it, all open PRs run. |
| `--harness` | What implements the PRs: `claude` (default) or `codex`. |
| `--audit` | End with a `slop-audit` by another provider than the one that wrote the code: Codex after Claude, Claude after Codex. Or name them: `--audit codex,antigravity`. |
| `--check "CMD"` | A command that must pass on `dev` after every PR. |
| `--model`, `--effort` | For the PRs. Default to `opus` for Claude, the configured model for Codex, and `high`. Audits use their own default model; Antigravity's is Gemini 4 Carbon (High). |
| `--timeout-minutes` | Longest one session or check may take (180). |
| `--min-free-gb` | Stop when less disk than this is free (3). |
| `--dry-run` | List what would run. |

Results are in `.plans/batch/`: `report.md`, `decisions.md` (choices made without
you), a log per session, and `BLOCKED.md` if an agent needs an answer. Answer it,
delete the file, and start the command again to continue. To stop a run after its
current session, create `.plans/batch/STOP`.

Pushing is turned off for these sessions, but they can run other commands without
asking, within the harness's automatic approvals. Use it only in repos where you accept that.
