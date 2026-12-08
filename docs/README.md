# Workflow model guide

Run `wf models` to see the current recommendations for Claude Code, Codex, and
Antigravity. Run `wf models standard` to get a single line for a model hint in a
cycle plan or handoff. From a checkout, you can also run
`python3 scripts/wf.py models`.

- **Light** fits mechanical edits, handoff summaries, and targeted read-only
  searches.
- **Standard** fits normal implementation, scoped fixes, settled specs, cycle
  planning, routine review, and retrospectives.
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
otherwise be passed to Codex. Keep deliberate model overrides in
`~/.config/wf-daily-brief.env` and choose a model supported by the configured
harness.
