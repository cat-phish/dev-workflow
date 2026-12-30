---
name: overnight
description: >-
  Prepare and start an unattended run of the current cycle's open PRs with
  `wf overnight`: settle open questions first, check the machine, then run one
  fresh Claude Code or Codex session per PR until a chosen PR or the slop-audit. Also
  reviews the result the next morning. Use when the user says "run this
  overnight", "overnight run", "run the cycle while I sleep", or "how did the
  overnight run go".
---

# Overnight

`wf overnight` runs the open PRs in `.plans/cycle-current.md` one after another.
Each PR gets its own fresh Claude Code or Codex session, so the context stays small. This
skill does the part that needs the user: everything that would otherwise stop the
run at 2 a.m.

Start a run only when the user asks for one. This skill can be started from any harness;
the harness that runs the PRs is a separate choice.

## What the runner does

- It gives each session the unattended rules (`OVERNIGHT_RULES` in
  `scripts/wf.py`): model and Plan mode are already approved, small unclear points
  are decided and written down, and only a serious question stops the run.
- It checks each PR itself: status `done`, merged into `dev`, clean tree, and the
  `--check` command passes. An unfinished PR gets up to 3 sessions, then the run
  stops, because later PRs build on it.
- It turns pushing off, uses the harness's automatic approvals, waits out usage limits, and
  stops when the disk is nearly full.
- It writes to `.plans/overnight/`: `report.md`, `decisions.md`, one log per
  session, and `BLOCKED.md` when it needs an answer.

## Before the run

1. **Pick the range.** Agree on the last PR and whether to end with `slop-audit`.
   Suggest stopping at a checkpoint the plan already names.
2. **Ask who does what.** Always ask before a run, even if the last run used the same
   setup. Use the harness's question tool if it has one:
   - **Who implements the PRs?** Claude Code (Opus) or Codex. Antigravity can't yet:
     its unattended mode got stuck on commits. Add `--harness` and `--model`.
   - **How thorough should the `slop-audit` be?** Say which level you recommend and why:
     - **None:** the user audits later.
     - **One audit:** by a provider that didn't write the code. Enough for a small or
       routine cycle.
     - **Two audits:** by the two providers that didn't write the code. For a big cycle,
       or one that touches migrations, permissions or stored data.
     - **Three audits:** Claude Code, Codex and Antigravity (Gemini 4 Carbon). For the
       riskiest cycles. It costs the most and takes the longest to compare.
   - **Which models?** Ask only for one or two audits, with the providers above as the
     recommendation. Add `--audit <names>`, such as `--audit codex,antigravity` or
     `--audit claude,codex,antigravity`.

   Each audit is independent and writes its own file. They are merged into one list the
   next morning, so more audits never mean more cleanup passes.
3. **Clear up questions.** Read the plan's header and every PR block in range. Look
   for "ask the user", "settle", open points, dependencies to install, spec gaps,
   and `/plan` Yes. Ask the user everything in one message, with a recommendation
   for each. Write the answers into the spec and the plan, so a fresh session finds
   them. Commit the spec changes to `dev`.
4. **Check the machine.**
   - `dev` is checked out and clean, and the `--check` command passes now.
   - The services the tests need are running.
   - There is enough free disk. Offer to clear caches; don't delete anything
     without a yes.
   - The machine stays awake.
5. **Show the plan.** Run `wf overnight --dry-run` with the final options. Tell the
   user the range, the model, and what they must do in the morning.

## Start it

Run this from the repo as a background task of this chat (Bash with
`run_in_background`). Don't start tmux or another multiplexer.

```sh
wf overnight --until <N> --harness <claude|codex> --audit <names> --check '<lint and test command>'
```

The chat has to stay open until the run ends. Tell the user that.

From Codex or Antigravity, run it outside the sandbox, because the sessions it starts
need the network and Git. If the harness can't keep a background command running, give
the user the command to run in a terminal of their own.

## Report progress in the chat

After every PR, post its result and the total progress. Start this wait as a second
background task. It ends at the next result, or when the run is no longer active:

```sh
from=<lines of report.md already reported, 0 at first>; r=.plans/overnight/report.md
until tail -n +$((from+1)) $r | grep -qE "^\*\*(PR [0-9]+ done|Stopped|Finished)|^PR [0-9]+ isn't finished|^Usage limit" \
  || flock -n .plans/overnight/lock true; do sleep 10; done
tail -n +$((from+1)) $r; echo "next from: $(wc -l < $r)"
grep -E '^### PR |^- \*\*Status:' .plans/cycle-current.md | paste - - | grep -c 'Status:\*\* done'
```

When it ends:

1. Start it again at once with the new `from`, unless the run has ended.
2. Post a short update, then end the turn. Don't review or fix anything while the run
   goes on:
   - what the PR added, in one or two plain sentences, and how long it took;
   - new lines in `decisions.md`, if any;
   - the total: "7 of 20 done, 2 h 10 min in, PR 8 is running". Give an estimate of the
     end only once 3 or more PRs show a pace.
3. Say clearly when a PR needs another session, a usage limit is being waited out, or
   the run stopped.

Report PR 1 with extra care: it shows whether permissions, tests and merging work
unattended. When the run itself ends, do "The next morning" below.

- **Follow it:** read `.plans/overnight/report.md`.
- **Stop after the current session:** `touch .plans/overnight/STOP`.

While it runs, don't edit files, switch branches or start another agent in that
repo. Heavy work elsewhere on the machine can make its tests time out.

## The next morning

1. Read `.plans/overnight/report.md`, `decisions.md` and `BLOCKED.md`. Run the check
   command again on `dev`.
2. Tell the user in plain words: which PRs are done, where it stopped and why, and
   every decision that was made without them. Ask about the ones that are hard to
   change later.
3. After an answer to `BLOCKED.md`, write it into the spec or plan, delete the file,
   and offer to start the run again. It continues at the first open PR.
4. With more than one audit, compare them: shared findings, then those only one has, each
   checked against the code. Put them in one `YYYY-MM-DD-cycle-audit.md` with one
   **Fix now** list and one backlog list, so there is still a single Cooldown pass.
5. List what was left for the user: rebuilding containers, trying the changes, and
   the audit's findings. Never push or release here; that is `release-promote`.
