---
name: security-audit
description: >-
  Run a structured defensive security review of one trust boundary or a fix
  diff, writing concise findings and lessons under docs/security/ and .plans/.
---

# Security Audit

Defensive audit of the user's own codebase. Scope each run to **one trust
boundary** or **one fix diff**—never audit an entire large repo in one prompt.

## Storage Rule (Public-Repo Safe)
- Write all raw scanner outputs, attack-surface maps, and **any unfixed or
  deferred findings** to gitignored **`.plans/security/`** (visible in
  `agent-docs-viewer`, never committed to git).
- Put only **sanitized, safe-to-publish** docs (high-level security model,
  hardening lessons after fixes ship) in tracked `docs/security/`.

## Bookmark
Once the mode and boundary (or fix diff) are agreed, follow the in-progress
bookmark rule in the global rules (check for an existing bookmark first) and
write `.plans/next.md` with
`Last completed: security-audit started (Mode <A|B|C>: <boundary or diff>)`,
`Next skill: security-audit`, the full output of `wf models deep`,
`Plan mode: No`, `Prompt: Use the security-audit skill, Mode <X>, on
<boundary or diff>; resume from .plans/security/.`,
`Read first: .plans/security/surface.md` (plus any findings file already
written), and `Waiting on: none`. Save findings to `.plans/security/` as you
confirm them, not only at the end, so a closed session loses little.

When the run ends, replace the bookmark: if fixes follow, write a `quick-fix`
handoff to `.plans/next.md` and print the `Next chat:` line. Otherwise move
`.plans/next-parked.md` back to `.plans/next.md` if it exists, or delete
`.plans/next.md`.

## Modes

### Mode A — Surface & Scanners (Setup)
1. Run available static scanners (`gitleaks`, `npm audit` / `pip-audit`,
   `semgrep`, `trivy` if installed). Deduplicate hits, drop test fixtures, list
   missing tools, and save raw summaries to `.plans/security/scanners.md`.
2. Map or update `.plans/security/surface.md`: table of numbered entry points
   (HTTP routes, webhooks, CLI, workers, imports) with `file:line`, auth/trust
   check (or `none found`), inputs, and dangerous sinks. List facts only; no
   recommendations.

### Mode B — Single Trust Boundary Review (Read-Only)
Read only the files and `surface.md` rows for the requested boundary (plus
callees needed to trace data flow). For each confirmed finding write:
- **ID & Severity:** `SEC-NN` + severity, noting whether it requires open
  registration, a server AI key, or a specific deployment config.
- **Attacker & Preconditions:** who, with what access.
- **Trace:** `file:line` hops from source to sink.
- **Fix (2–4 lines)** + **Who could be affected** (shared IPs, big workspaces,
  legitimate edge cases).
- **Failing test description** (describe the regression test; no exploits).
- Also list what you checked and found safe. Save findings to
  `.plans/security/findings/` (never commit unfixed findings to a public repo).

### Mode C — Attack the Fix Diff
Before approving any security fix PR:
1. Try to defeat the fix with lying inputs (headers/sizes disagreeing with
   bytes, symlinks, race conditions, DNS rebinding, unencoded path chars).
2. List every new limit, env var, and default added, and call out anyone who
   might get locked out unfairly.
3. Confirm a regression test fails without the fix and passes with it.
