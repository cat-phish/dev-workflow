# Workflow changes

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
