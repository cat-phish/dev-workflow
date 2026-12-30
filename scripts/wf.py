#!/usr/bin/env python3
"""wf — Central CLI for dev-workflow management, multi-harness sync, and daily briefs.

Stdlib only (Python 3.11+).

Subcommands:
    wf sync-global [--dry-run] [--no-hook]
    wf init <dir> --stack <python-react|ts-monorepo|node|minimal> [--name <name>] [--manual-test-target TARGET]
    wf adopt <dir> [--dry-run] [--manual-test-target TARGET]
    wf doctor [dir]
    wf update <dir> [--dry-run] [--force]
    wf models [light|standard|deep] [--hint TEXT]
    wf next [dir] [--all] [--json]
    wf overnight [dir] [--until N] [--harness claude|codex] [--audit [HARNESSES]] [--check CMD] [--dry-run]
    wf brief (--init | --context | --mark-done | --run) [options]
"""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

WORKFLOW_VERSION = 1
MANUAL_TEST_TARGETS = {"1": "local-dev", "2": "testing-branch"}
WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()
CODE_ROOT = Path(os.environ.get("WF_CODE_ROOT", str(HOME / "code"))).resolve()
BRIEFS_ROOT = Path(os.environ.get("WF_BRIEFS_ROOT", str(CODE_ROOT / "briefs"))).resolve()
BRIEFS_STATE = BRIEFS_ROOT / ".state.json"
# Briefs run only on machines where this file exists.
BRIEF_MARKER = HOME / ".config" / "wf-brief-enabled"

DEFAULT_BRIEF_IGNORE = ["briefs", "dev-workflow"]
BRIEF_GIT_SUBCOMMANDS = ("diff", "show", "log", "status")


def brief_claude_allowed_tools(changed: list[dict]) -> str:
    """Allow-list for the headless brief: writes only under briefs/docs, read-only git."""
    docs = f"/{BRIEFS_ROOT / 'docs'}/**"  # leading // = absolute path in permission rules
    # Edit(path) covers Write too; Claude ignores path-scoped Write rules.
    rules = ["Read", "Grep", "Glob", "WebSearch", f"Edit({docs})", "Bash(wf brief *)"]
    # Pin each repo path: a * before the subcommand would also match `-c` / `--exec-path`.
    prefixes = ["git"] + [f"git -C {path}" for r in changed for path in (r["name"], CODE_ROOT / r["name"])]
    for prefix in prefixes:
        for sub in BRIEF_GIT_SUBCOMMANDS:
            rules += [f"Bash({prefix} {sub})", f"Bash({prefix} {sub} *)"]
    return ",".join(rules)
MODEL_HINTS = {
    "light": "Claude Code: Sonnet 5.5 (Low), Codex: GPT-6.2 Sol (Low), Antigravity: Gemini 4 Hydrogen (Medium)",
    "standard": "Claude Code: Opus 5.5 (Medium), Codex: GPT-6.3 Astra (Medium), Antigravity: Gemini 4 Neon (High)",
    "deep": "Claude Code: Opus 5.5 (High), Codex: GPT-6.3 Astra (High), Antigravity: Gemini 4 Carbon (High)",
}
CODEX_APPROVAL_DEFAULTS = {
    "approval_policy": "on-request",
    "approvals_reviewer": "auto_review",
}
ANTIGRAVITY_SETTINGS_SCHEMA = "https://antigravity.google/schemas/v1/settings.json"
ANTIGRAVITY_SCALAR_DEFAULTS = {
    "agentMode": "auto",
    "enableTerminalSandbox": True,
    "toolPermission": "proceed-in-sandbox",
    "allowNonWorkspaceAccess": False,
}
PONYTAIL_SKILLS = [
    "ponytail",
    "ponytail-audit",
    "ponytail-debt",
    "ponytail-gain",
    "ponytail-help",
    "ponytail-review",
]


def log(msg: str) -> None:
    print(msg)


def run_git(repo: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip("\r\n")


def ensure_symlink(target: Path, link_path: Path, dry_run: bool) -> str:
    """Create or update link_path -> target. Backs up regular files before replacing."""
    if link_path.is_symlink():
        current = link_path.resolve()
        if current == target.resolve():
            return f"  ok      {link_path} -> {target}"
        action = f"  relink  {link_path} -> {target} (was {link_path.readlink()})"
        if not dry_run:
            link_path.unlink()
            link_path.symlink_to(target)
        return action

    if link_path.exists():
        backup = link_path.with_name(link_path.name + ".pre-wf.bak")
        action = f"  backup  {link_path} -> {backup}; link -> {target}"
        if not dry_run:
            if backup.exists():
                backup = link_path.with_name(
                    f"{link_path.name}.pre-wf-{dt.datetime.now().strftime('%Y%m%d%H%M%S')}.bak"
                )
            shutil.move(str(link_path), str(backup))
            link_path.symlink_to(target)
        return action

    action = f"  link    {link_path} -> {target}"
    if not dry_run:
        link_path.parent.mkdir(parents=True, exist_ok=True)
        link_path.symlink_to(target)
    return action


def remove_claude_context_nudge(hook_path: Path, dry_run: bool) -> str:
    settings_path = HOME / ".claude" / "settings.json"
    if not settings_path.is_file():
        return f"  skip    {settings_path} not found"

    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return f"  WARN    {settings_path} has invalid JSON ({exc})"
    if not isinstance(data, dict) or not isinstance(data.get("hooks"), dict):
        return "  ok      No legacy Claude context reminder to remove"
    hooks = data["hooks"]
    stop_entries = hooks.get("Stop")
    if not isinstance(stop_entries, list):
        return "  ok      No legacy Claude context reminder to remove"
    cmd = f"python3 {hook_path}"

    kept_entries = []
    for entry in stop_entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list):
            kept_entries.append(entry)
            continue
        kept_hooks = [
            hook for hook in entry["hooks"]
            if not (isinstance(hook, dict) and hook.get("type") == "command" and hook.get("command") == cmd)
        ]
        if kept_hooks == entry["hooks"]:
            kept_entries.append(entry)
        elif kept_hooks:
            kept_entries.append({**entry, "hooks": kept_hooks})
    if kept_entries == stop_entries:
        return "  ok      No legacy Claude context reminder to remove"
    if kept_entries:
        hooks["Stop"] = kept_entries
    else:
        del hooks["Stop"]
    if not dry_run:
        settings_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return f"  update  Remove legacy Claude context reminder from {settings_path}"


def sync_codex_approval_defaults(config_path: Path, dry_run: bool) -> str:
    """Ensure Codex approval defaults exist at top level of config.toml without clobbering overrides."""
    if not config_path.is_file():
        lines = [f'{k} = "{v}"\n' for k, v in CODEX_APPROVAL_DEFAULTS.items()]
        content = "".join(lines)
        if not dry_run:
            config_path.parent.mkdir(parents=True, exist_ok=True)
            config_path.write_text(content, encoding="utf-8")
        summary = ", ".join(f'{k}="{v}"' for k, v in CODEX_APPROVAL_DEFAULTS.items())
        return f"  create  {config_path} ({summary})"

    raw = config_path.read_text(encoding="utf-8")
    try:
        parsed = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as exc:
        return f"  skip    {config_path} has invalid TOML ({exc})"

    missing = {k: v for k, v in CODEX_APPROVAL_DEFAULTS.items() if k not in parsed}
    custom = {k: parsed[k] for k, v in CODEX_APPROVAL_DEFAULTS.items() if k in parsed and parsed[k] != v}

    if not missing:
        if custom:
            kept = ", ".join(f"{k}={v!r}" for k, v in custom.items())
            return f"  keep    {config_path} has custom Codex approval setting(s): {kept}"
        return f"  ok      Codex approval defaults already set in {config_path}"

    lines = raw.splitlines(keepends=True)
    first_table_idx = next((i for i, line in enumerate(lines) if re.match(r"^\s*\[", line)), None)
    insert_lines = [f'{k} = "{v}"\n' for k, v in missing.items()]

    if first_table_idx is not None:
        insert_idx = first_table_idx
        while insert_idx > 0 and lines[insert_idx - 1].strip() == "":
            insert_idx -= 1
        if insert_idx > 0 and not lines[insert_idx - 1].endswith("\n"):
            lines[insert_idx - 1] += "\n"
        updated = "".join(lines[:insert_idx] + insert_lines + lines[insert_idx:])
    else:
        prefix = raw
        if prefix and not prefix.endswith("\n"):
            prefix += "\n"
        updated = prefix + "".join(insert_lines)

    # Sanity-check generated TOML before writing.
    tomllib.loads(updated)
    if not dry_run:
        config_path.write_text(updated, encoding="utf-8")

    added = ", ".join(f'{k}="{v}"' for k, v in missing.items())
    if custom:
        kept = ", ".join(f"{k}={v!r}" for k, v in custom.items())
        return f"  update  Set Codex approval defaults in {config_path} ({added}; kept {kept})"
    return f"  update  Set Codex approval defaults in {config_path} ({added})"


def antigravity_default_deny_rules(home: Path) -> list[str]:
    return [
        "command(rm -rf)",
        "command(sudo)",
        "command(git push --force)",
        "command(git push -f)",
        f"read_file({(home / '.ssh').as_posix()})",
        f"read_file({(home / '.aws').as_posix()})",
        f"read_file({(home / '.gnupg').as_posix()})",
        f"read_file({(home / '.git-credentials').as_posix()})",
    ]


def sync_antigravity_defaults(settings_path: Path, home: Path, dry_run: bool) -> str:
    """Ensure Antigravity CLI defaults and deny guardrails exist in settings.json without clobbering overrides."""
    default_denies = antigravity_default_deny_rules(home)

    if not settings_path.is_file():
        payload = {
            "$schema": ANTIGRAVITY_SETTINGS_SCHEMA,
            **ANTIGRAVITY_SCALAR_DEFAULTS,
            "permissions": {
                "deny": list(default_denies),
            },
        }
        if not dry_run:
            settings_path.parent.mkdir(parents=True, exist_ok=True)
            settings_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return (
            f"  create  {settings_path} "
            f'(agentMode="auto", sandbox on, {len(default_denies)} deny guardrails)'
        )

    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return f"  skip    {settings_path} has invalid JSON ({exc})"

    if not isinstance(data, dict):
        return f"  skip    {settings_path} root must be a JSON object"

    changed = False
    added_scalars: dict[str, object] = {}
    custom_scalars: dict[str, object] = {}
    added_denies: list[str] = []

    if "$schema" not in data:
        data["$schema"] = ANTIGRAVITY_SETTINGS_SCHEMA
        changed = True

    for key, default_val in ANTIGRAVITY_SCALAR_DEFAULTS.items():
        if key not in data:
            data[key] = default_val
            added_scalars[key] = default_val
            changed = True
        elif data[key] != default_val:
            custom_scalars[key] = data[key]

    perms = data.get("permissions")
    if perms is None:
        perms = {}
        data["permissions"] = perms
        changed = True
    if not isinstance(perms, dict):
        return f"  skip    {settings_path} has non-object 'permissions' field"

    deny_list = perms.get("deny")
    if deny_list is None:
        deny_list = []
        perms["deny"] = deny_list
        changed = True
    if not isinstance(deny_list, list):
        return f"  skip    {settings_path} has non-list 'permissions.deny' field"

    for rule in default_denies:
        if rule not in deny_list:
            deny_list.append(rule)
            added_denies.append(rule)
            changed = True

    if not changed:
        if custom_scalars:
            kept = ", ".join(f"{k}={v!r}" for k, v in custom_scalars.items())
            return f"  keep    {settings_path} has custom Antigravity setting(s): {kept}"
        return f"  ok      Antigravity defaults and deny guardrails already set in {settings_path}"

    if not dry_run:
        settings_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    parts: list[str] = []
    if added_scalars:
        parts.append(", ".join(f"{k}={v!r}" for k, v in added_scalars.items()))
    if added_denies:
        parts.append(f"+{len(added_denies)} deny rule(s)")
    if not parts:
        parts.append("added $schema")
    if custom_scalars:
        kept = ", ".join(f"{k}={v!r}" for k, v in custom_scalars.items())
        parts.append(f"kept {kept}")
    return f"  update  Updated Antigravity defaults in {settings_path} ({'; '.join(parts)})"


def resolve_plugin_install(
    plugin_key: str,
    fallback_cache_dir: Path | None = None,
    home: Path | None = None,
) -> tuple[Path | None, bool]:
    """Return (install_path, has_user_scope) for an installed Claude plugin."""
    h = home or HOME
    installed_file = h / ".claude" / "plugins" / "installed_plugins.json"
    best_path: Path | None = None
    has_user_scope = False

    if installed_file.is_file():
        try:
            data = json.loads(installed_file.read_text(encoding="utf-8"))
            entries = data.get("plugins", {}).get(plugin_key, [])
            for entry in entries:
                p = Path(entry.get("installPath", ""))
                if not p.is_dir():
                    continue
                if entry.get("scope") == "user":
                    best_path = p
                    has_user_scope = True
                    break
                if best_path is None:
                    best_path = p
        except (OSError, json.JSONDecodeError):
            pass

    if best_path is None and fallback_cache_dir and fallback_cache_dir.is_dir():
        versions = sorted(
            (p for p in fallback_cache_dir.iterdir() if p.is_dir() and (p / "skills").is_dir()),
            key=lambda p: p.name,
            reverse=True,
        )
        if versions:
            best_path = versions[0]

    return best_path, has_user_scope


def codex_plugin_installed(plugin_name: str, home: Path | None = None) -> bool:
    h = home or HOME
    cache_dir = h / ".codex" / "plugins" / "cache" / plugin_name / plugin_name
    return cache_dir.is_dir() and any(p.is_dir() for p in cache_dir.iterdir())


def cmd_sync_global(args: argparse.Namespace) -> int:
    dry = args.dry_run
    mode = "DRY RUN" if dry else "APPLY"
    log(f"=== wf sync-global ({mode}) ===")

    rules_src = WORKFLOW_ROOT / "global" / "RULES.md"
    skills_dir = WORKFLOW_ROOT / "skills"
    skill_paths = sorted(p for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())

    log("\n[1] Global Rules:")
    rule_targets = [
        HOME / ".claude" / "CLAUDE.md",
        HOME / ".codex" / "AGENTS.md",
        HOME / ".gemini" / "config" / "AGENTS.md",
    ]
    for dst in rule_targets:
        log(ensure_symlink(rules_src, dst, dry))

    log(f"\n[2] Global Skills ({len(skill_paths)} portable skills):")
    skill_roots = [
        ("Claude", HOME / ".claude" / "skills"),
        ("Codex", HOME / ".codex" / "skills"),
        ("Antigravity", HOME / ".gemini" / "config" / "skills"),
    ]
    for label, root in skill_roots:
        log(f"  -- {label} ({root}) --")
        # Prune stale symlinks that point into this repo's skills/ dir (e.g. after a rename)
        if root.is_dir():
            active_names = {s.name for s in skill_paths}
            for existing in sorted(root.iterdir()):
                if existing.is_symlink() and existing.name not in active_names:
                    try:
                        resolved = existing.resolve(strict=False)
                        if resolved.is_relative_to(skills_dir.resolve()):
                            log(f"  prune   {existing} (stale skill symlink)")
                            if not dry:
                                existing.unlink()
                    except OSError:
                        pass
        for skill in skill_paths:
            log("  " + ensure_symlink(skill, root / skill.name, dry).strip())

    if not args.no_hook:
        log("\n[3] Legacy Claude Code Context-Nudge Hook:")
        hook_dst = HOME / ".claude" / "hooks" / "wf-context-nudge.py"
        log(remove_claude_context_nudge(hook_dst, dry))

    log("\n[4] CLI Symlink (~/.local/bin/wf):")
    wf_src = WORKFLOW_ROOT / "scripts" / "wf.py"
    wf_dst = HOME / ".local" / "bin" / "wf"
    log(ensure_symlink(wf_src, wf_dst, dry))
    if not dry:
        wf_src.chmod(wf_src.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    log("\n[5] Third-Party Plugin Skill Bridges (ponytail, caveman):")
    ponytail_path, _ = resolve_plugin_install(
        "ponytail@ponytail",
        HOME / ".codex" / "plugins" / "cache" / "ponytail" / "ponytail",
    )
    if ponytail_path:
        agy_skills = HOME / ".gemini" / "config" / "skills"
        for name in PONYTAIL_SKILLS:
            src = ponytail_path / "skills" / name
            if (src / "SKILL.md").is_file():
                log("  " + ensure_symlink(src, agy_skills / name, dry).strip())
    else:
        log("  skip    ponytail not installed (run: claude plugin install ponytail@ponytail --scope user)")

    caveman_path, _ = resolve_plugin_install("caveman@caveman")
    if caveman_path and (caveman_path / "skills" / "caveman" / "SKILL.md").is_file():
        src = caveman_path / "skills" / "caveman"
        for root in (HOME / ".codex" / "skills", HOME / ".gemini" / "config" / "skills"):
            log("  " + ensure_symlink(src, root / "caveman", dry).strip())
    else:
        log("  skip    caveman not installed (run: claude plugin install caveman@caveman --scope user)")

    log("\n[6] Codex Approval Defaults (~/.codex/config.toml):")
    log(sync_codex_approval_defaults(HOME / ".codex" / "config.toml", dry))

    log("\n[7] Antigravity Defaults & Guardrails (~/.gemini/antigravity-cli/settings.json):")
    log(sync_antigravity_defaults(HOME / ".gemini" / "antigravity-cli" / "settings.json", HOME, dry))

    log("\nDone." if not dry else "\nDry run complete (no files changed). Run without --dry-run to apply.")
    return 0


def render_template(src: Path, replacements: dict[str, str]) -> str:
    text = src.read_text(encoding="utf-8")
    for k, v in replacements.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def write_if_missing(dst: Path, content: str, dry_run: bool, executable: bool = False) -> str:
    if dst.exists():
        return f"  exists  {dst}"
    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(content, encoding="utf-8")
        if executable:
            dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return f"  create  {dst}"


def ensure_gitignore_line(repo: Path, line: str, dry_run: bool) -> str:
    gi = repo / ".gitignore"
    existing = gi.read_text(encoding="utf-8").splitlines() if gi.is_file() else []
    if line in existing:
        return f"  ok      .gitignore already has {line!r}"
    if not dry_run:
        with gi.open("a", encoding="utf-8") as f:
            if existing and existing[-1] != "":
                f.write("\n")
            f.write(line + "\n")
    return f"  append  {line!r} to {gi}"


def choose_manual_test_target(manifest: Path, args: argparse.Namespace) -> str | None:
    if manifest.exists() or args.manual_test_target or args.dry_run or not sys.stdin.isatty():
        return args.manual_test_target

    log("Where do you manually test releases?")
    log("  1. Run dev on the machine that hosts the app (local-dev)")
    log("  2. Use a separate testing environment (testing-branch)")
    while True:
        try:
            answer = input("Choose 1 or 2: ").strip()
        except (EOFError, KeyboardInterrupt):
            sys.exit("\nSetup cancelled.")
        if answer in MANUAL_TEST_TARGETS:
            return MANUAL_TEST_TARGETS[answer]
        log("Enter 1 or 2 to choose a manual test target.")


def workflow_toml_content(
    project_name: str,
    stack: str,
    specs_dir: str = "docs/specs",
    backlog: str = "BACKLOG.md",
    *,
    manual_test_target: str | None = None,
) -> str:
    content = (
        f'version = {WORKFLOW_VERSION}\n'
        f'project = "{project_name}"\n'
        f'stack = "{stack}"\n'
        f'managed_by = "dev-workflow"\n\n'
        f'[specs]\n'
        f'dir = "{specs_dir}"\n'
        f'backlog = "{backlog}"\n'
        f'check_overview = true\n\n'
        f'[ratchet]\n'
        f'max_lines = 600\n'
    )
    if manual_test_target is not None:
        content += f'\n[release]\nmanual_test_target = "{manual_test_target}"\n'
    return content


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.dir).expanduser().resolve()
    name = args.name or target.name
    dry = args.dry_run
    manifest = target / ".workflow.toml"
    manual_test_target = choose_manual_test_target(manifest, args)
    replacements = {
        "PROJECT_NAME": name,
        "TODAY": dt.date.today().isoformat(),
        "STACK": args.stack,
    }
    log(f"=== wf init {target} (stack={args.stack}) ===")

    base_dir = WORKFLOW_ROOT / "templates" / "base"
    for src in sorted(base_dir.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(base_dir)
        is_tmpl = rel.name.endswith(".tmpl")
        out_rel = rel.with_name(rel.name[:-5]) if is_tmpl else rel
        dst = target / out_rel
        content = render_template(src, replacements) if is_tmpl else src.read_text(encoding="utf-8")
        exe = src.parent.name == ".githooks"
        log(write_if_missing(dst, content, dry, executable=exe))

    # Stack-specific pre-commit config
    stack_precommit = WORKFLOW_ROOT / "templates" / "stacks" / args.stack / ".pre-commit-config.yaml"
    if stack_precommit.is_file():
        log(write_if_missing(target / ".pre-commit-config.yaml", stack_precommit.read_text(encoding="utf-8"), dry))

    # Shared scripts
    for script_name in ("spec.py", "loc_ratchet.py"):
        src_script = WORKFLOW_ROOT / "scripts" / script_name
        log(write_if_missing(target / "scripts" / script_name, src_script.read_text(encoding="utf-8"), dry, executable=True))

    # .workflow.toml
    content = workflow_toml_content(name, args.stack, manual_test_target=manual_test_target)
    log(write_if_missing(manifest, content, dry))

    # Symlinks for Claude compatibility
    if not dry:
        (target / ".agents" / "skills").mkdir(parents=True, exist_ok=True)
        (target / ".claude").mkdir(parents=True, exist_ok=True)
        (target / ".plans").mkdir(parents=True, exist_ok=True)
        claude_md = target / "CLAUDE.md"
        if not claude_md.exists() and not claude_md.is_symlink():
            claude_md.symlink_to("AGENTS.md")
        claude_skills = target / ".claude" / "skills"
        if not claude_skills.exists() and not claude_skills.is_symlink():
            claude_skills.symlink_to("../.agents/skills")
    log(f"  link    {target / 'CLAUDE.md'} -> AGENTS.md")
    log(f"  link    {target / '.claude' / 'skills'} -> ../.agents/skills")

    for entry in (".plans/", ".claude/settings.local.json"):
        log(ensure_gitignore_line(target, entry, dry))

    log("\nNext steps:")
    log(f"  1. cd {target} && git init -b dev")
    log("  2. Fill in AGENTS.md and docs/architecture.md for your stack (or let the brainstorm skill do it).")
    log("  3. Run `pre-commit install` (or configure .githooks) and `python3 scripts/spec.py lint`.")
    log('  4. git add -A && git commit -m "chore: initial workflow scaffold"')
    log(f"  5. wf doctor {target}")
    log("  6. In a fresh chat inside the repo: Use the grill skill to shape the first features.")
    return 0


def cmd_adopt(args: argparse.Namespace) -> int:
    target = Path(args.dir).expanduser().resolve()
    if not target.is_dir():
        sys.exit(f"Directory not found: {target}")
    dry = args.dry_run
    name = target.name
    manifest = target / ".workflow.toml"
    manual_test_target = choose_manual_test_target(manifest, args)
    log(f"=== wf adopt {target} ({'DRY RUN' if dry else 'APPLY'}) ===")

    # Detect existing specs/backlog paths so adopt doesn't break existing repos
    specs_dir = "docs/specs"
    if not (target / "docs" / "specs").is_dir() and (target / "specs").is_dir():
        specs_dir = "specs"
    backlog = "BACKLOG.md"
    if not (target / "BACKLOG.md").is_file() and (target / "docs" / "backlog.md").is_file():
        backlog = "docs/backlog.md"

    stack = "minimal"
    if (target / "backend" / "pyproject.toml").is_file():
        stack = "python-react"
    elif (target / "package.json").is_file() and (target / "shared").is_dir():
        stack = "ts-monorepo"
    elif (target / "package.json").is_file():
        stack = "node"

    content = workflow_toml_content(name, stack, specs_dir, backlog, manual_test_target=manual_test_target)
    log(write_if_missing(manifest, content, dry))
    for script_name in ("spec.py", "loc_ratchet.py"):
        src_script = WORKFLOW_ROOT / "scripts" / script_name
        log(write_if_missing(target / "scripts" / script_name, src_script.read_text(encoding="utf-8"), dry, executable=True))

    replacements = {"PROJECT_NAME": name, "TODAY": dt.date.today().isoformat(), "STACK": stack}
    optional_docs = [
        ("docs/glossary.md.tmpl", "docs/glossary.md"),
        ("docs/adr/000-template.md", "docs/adr/000-template.md"),
        ("docs/README.md.tmpl", "docs/README.md"),
        ("docs/CHANGELOG.md.tmpl", "docs/CHANGELOG.md"),
        ("CONTRIBUTING.md.tmpl", "CONTRIBUTING.md"),
    ]
    base_dir = WORKFLOW_ROOT / "templates" / "base"
    for src_rel, dst_rel in optional_docs:
        src = base_dir / src_rel
        content = render_template(src, replacements) if src_rel.endswith(".tmpl") else src.read_text(encoding="utf-8")
        log(write_if_missing(target / dst_rel, content, dry))

    for entry in (".plans/", ".claude/settings.local.json"):
        log(ensure_gitignore_line(target, entry, dry))

    log("\nRun `wf doctor` on this repo to see remaining parity items (such as symlink direction or moving specs/ under docs/).")
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    target = Path(args.dir).expanduser().resolve()
    wf_toml = target / ".workflow.toml"
    if not wf_toml.is_file():
        sys.exit(f"No .workflow.toml found in {target}. Run `wf adopt {target}` first.")
    dry = args.dry_run
    log(f"=== wf update {target} ({'DRY RUN' if dry else 'APPLY'}) ===")
    for script_name in ("spec.py", "loc_ratchet.py"):
        src = WORKFLOW_ROOT / "scripts" / script_name
        dst = target / "scripts" / script_name
        src_text = src.read_text(encoding="utf-8")
        if dst.is_file() and dst.read_text(encoding="utf-8") == src_text:
            log(f"  ok      {dst} is up to date")
            continue
        if dst.is_file() and not args.force:
            log(f"  skip    {dst} differs from the shared script; --force overwrites local changes")
            continue
        log(f"  update  {dst}")
        if not dry:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(src_text, encoding="utf-8")
            dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return 0


def check_claude_global_automode(data: dict) -> str | None:
    """Return a warning if global Claude autoMode.environment looks locked to a single repo."""
    auto_mode = data.get("autoMode")
    if not isinstance(auto_mode, dict):
        return None
    env = auto_mode.get("environment")
    if not isinstance(env, list):
        return None
    env_text = "\n".join(str(item) for item in env)
    if re.search(r"\*\*Trusted repo\*\*:", env_text) or re.search(
        r"The trusted repo \([^)]+\) and its origin remote only", env_text, flags=re.IGNORECASE
    ):
        return (
            "~/.claude/settings.json autoMode.environment appears locked to a single repo "
            "(generalize it in ~/.claude/settings.json; Claude ignores autoMode in project .claude/settings*.json)"
        )
    return None


def collect_global_doctor_results(home: Path | None = None) -> list[tuple[str, str]]:
    """Run global harness sync checks and return a list of ('OK'|'WARN', message) tuples."""
    h = home or HOME
    results: list[tuple[str, str]] = []
    rules_src = (WORKFLOW_ROOT / "global" / "RULES.md").resolve()
    for label, path in (
        ("Claude rules", h / ".claude" / "CLAUDE.md"),
        ("Codex rules", h / ".codex" / "AGENTS.md"),
        ("Antigravity rules", h / ".gemini" / "config" / "AGENTS.md"),
    ):
        if path.is_symlink() and path.resolve() == rules_src:
            results.append(("OK", f"{label}: {path}"))
        else:
            results.append(("WARN", f"{label}: {path} not linked to {rules_src}"))

    # Check global Claude autoMode scope.
    claude_settings = h / ".claude" / "settings.json"
    if claude_settings.is_file():
        raw = claude_settings.read_text(encoding="utf-8")
        try:
            claude_data = json.loads(raw)
        except json.JSONDecodeError as exc:
            results.append(("WARN", f"{claude_settings} has invalid JSON ({exc})"))
        else:
            if isinstance(claude_data, dict):
                automode_warn = check_claude_global_automode(claude_data)
                if automode_warn:
                    results.append(("WARN", automode_warn))
                elif "autoMode" in claude_data:
                    results.append(("OK", "Claude global autoMode configured"))

    codex_config = h / ".codex" / "config.toml"
    if codex_config.is_file():
        try:
            codex_data = tomllib.loads(codex_config.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            results.append(("WARN", f"{codex_config} has invalid TOML ({exc})"))
        else:
            missing_codex = [k for k in CODEX_APPROVAL_DEFAULTS if k not in codex_data]
            if not missing_codex:
                if all(codex_data.get(k) == v for k, v in CODEX_APPROVAL_DEFAULTS.items()):
                    summary = ", ".join(f'{k}="{v}"' for k, v in CODEX_APPROVAL_DEFAULTS.items())
                    results.append(("OK", f"Codex approval defaults ({summary})"))
                else:
                    current = ", ".join(f"{k}={codex_data.get(k)!r}" for k in CODEX_APPROVAL_DEFAULTS)
                    results.append(("OK", f"Codex approval config (custom: {current})"))
            else:
                results.append(
                    (
                        "WARN",
                        f"Codex approval defaults missing in {codex_config}: "
                        f"{', '.join(missing_codex)} (run `wf sync-global`)",
                    )
                )
    else:
        results.append(("WARN", f"{codex_config} not found (run `wf sync-global` to set Codex approval defaults)"))

    agy_settings = h / ".gemini" / "antigravity-cli" / "settings.json"
    if agy_settings.is_file():
        try:
            agy_data = json.loads(agy_settings.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            results.append(("WARN", f"{agy_settings} has invalid JSON ({exc})"))
        else:
            if not isinstance(agy_data, dict):
                results.append(("WARN", f"{agy_settings} root must be a JSON object"))
            else:
                missing_agy = [k for k in ANTIGRAVITY_SCALAR_DEFAULTS if k not in agy_data]
                perms = agy_data.get("permissions")
                deny_list = perms.get("deny", []) if isinstance(perms, dict) else []
                if not isinstance(deny_list, list):
                    deny_list = []
                default_denies = antigravity_default_deny_rules(h)
                missing_denies = [r for r in default_denies if r not in deny_list]

                if not missing_agy and not missing_denies:
                    if all(agy_data.get(k) == v for k, v in ANTIGRAVITY_SCALAR_DEFAULTS.items()):
                        results.append(
                            (
                                "OK",
                                f'Antigravity defaults (agentMode="auto", sandbox on, '
                                f"{len(deny_list)} deny guardrail(s))",
                            )
                        )
                    else:
                        current = ", ".join(f"{k}={agy_data.get(k)!r}" for k in ANTIGRAVITY_SCALAR_DEFAULTS)
                        results.append(("OK", f"Antigravity config (custom: {current}; {len(deny_list)} deny guardrail(s))"))
                else:
                    gaps: list[str] = []
                    if missing_agy:
                        gaps.append(f"keys: {', '.join(missing_agy)}")
                    if missing_denies:
                        gaps.append(f"{len(missing_denies)} deny guardrail(s)")
                    results.append(
                        (
                            "WARN",
                            f"Antigravity defaults/guardrails missing in {agy_settings} "
                            f"({'; '.join(gaps)}; run `wf sync-global`)",
                        )
                    )
    else:
        results.append(
            ("WARN", f"{agy_settings} not found (run `wf sync-global` to set Antigravity defaults & guardrails)")
        )

    skills = sorted(p.name for p in (WORKFLOW_ROOT / "skills").iterdir() if (p / "SKILL.md").is_file())
    for label, sroot in (
        ("Claude skills", h / ".claude" / "skills"),
        ("Codex skills", h / ".codex" / "skills"),
        ("Antigravity skills", h / ".gemini" / "config" / "skills"),
    ):
        missing = [s for s in skills if not (sroot / s).is_symlink()]
        if not missing:
            results.append(("OK", f"{label}: all {len(skills)} skills linked"))
        else:
            results.append(("WARN", f"{label}: missing {len(missing)} ({', '.join(missing[:4])}...)"))

    # Third-party plugin parity (ponytail + core caveman)
    ponytail_path, ponytail_user = resolve_plugin_install(
        "ponytail@ponytail",
        h / ".codex" / "plugins" / "cache" / "ponytail" / "ponytail",
        home=h,
    )
    if ponytail_user:
        results.append(("OK", f"Claude plugin ponytail@ponytail (user scope, {ponytail_path.name if ponytail_path else '?'})"))
    else:
        results.append(
            ("WARN", "Claude plugin ponytail@ponytail not installed at user scope (run: claude plugin install ponytail@ponytail --scope user)")
        )

    if codex_plugin_installed("ponytail", home=h):
        results.append(("OK", "Codex plugin ponytail@ponytail installed"))
    else:
        results.append(("WARN", "Codex plugin ponytail@ponytail not installed (run: codex plugin add ponytail@ponytail)"))

    if ponytail_path:
        agy_skills = h / ".gemini" / "config" / "skills"
        stale = [
            name
            for name in PONYTAIL_SKILLS
            if not (
                (agy_skills / name).is_symlink()
                and (agy_skills / name).resolve() == (ponytail_path / "skills" / name).resolve()
            )
        ]
        if not stale:
            results.append(("OK", f"Antigravity ponytail bridge: all {len(PONYTAIL_SKILLS)} skills current ({ponytail_path.name})"))
        else:
            results.append(("WARN", f"Antigravity ponytail bridge: missing/stale {', '.join(stale)} (run: wf sync-global)"))

    caveman_path, caveman_user = resolve_plugin_install("caveman@caveman", home=h)
    if caveman_user and caveman_path:
        results.append(("OK", f"Claude plugin caveman@caveman (user scope, {caveman_path.name})"))
        caveman_src = (caveman_path / "skills" / "caveman").resolve()
        for label, link in (
            ("Codex caveman bridge", h / ".codex" / "skills" / "caveman"),
            ("Antigravity caveman bridge", h / ".gemini" / "config" / "skills" / "caveman"),
        ):
            if link.is_symlink() and link.resolve() == caveman_src:
                results.append(("OK", f"{label}: current ({caveman_path.name})"))
            else:
                results.append(("WARN", f"{label}: missing/stale (run: wf sync-global)"))
    else:
        results.append(("WARN", "Claude plugin caveman@caveman not installed at user scope"))

    return results


def cmd_doctor(args: argparse.Namespace) -> int:
    issues = 0
    log("=== wf doctor: Global Harness Sync ===")
    for level, msg in collect_global_doctor_results():
        log(f"  {level:<5} {msg}")
        if level == "WARN":
            issues += 1

    if args.dir:
        repo = Path(args.dir).expanduser().resolve()
        log(f"\n=== wf doctor: Project Parity ({repo.name}) ===")
        agents = repo / "AGENTS.md"
        claude = repo / "CLAUDE.md"
        if agents.is_file() and not agents.is_symlink() and claude.is_symlink():
            log("  OK    AGENTS.md is canonical; CLAUDE.md is a symlink")
        else:
            log("  WARN  AGENTS.md should be the real file with CLAUDE.md -> AGENTS.md symlink")
            issues += 1

        for check_path, label in (
            (repo / ".workflow.toml", ".workflow.toml manifest"),
            (repo / "CONTRIBUTING.md", "CONTRIBUTING.md"),
            (repo / "docs" / "architecture.md", "docs/architecture.md"),
            (repo / "docs" / "glossary.md", "docs/glossary.md"),
            (repo / "docs" / "specs", "docs/specs/ (visible in agent-docs-viewer)"),
            (repo / "docs" / "api" / "README.md", "docs/api/README.md"),
            (repo / "docs" / "testing-checklist.md", "docs/testing-checklist.md"),
            (repo / "docs" / "README.md", "docs/README.md (agent draft)"),
            (repo / "docs" / "CHANGELOG.md", "docs/CHANGELOG.md (agent draft)"),
            (repo / "scripts" / "spec.py", "scripts/spec.py"),
        ):
            if check_path.exists():
                log(f"  OK    {label}")
            else:
                log(f"  WARN  missing {label}")
                issues += 1

        if (repo / "specs").is_dir() and not (repo / "docs" / "specs").is_dir():
            log("  WARN  root specs/ is hidden from agent-docs-viewer (move to docs/specs/)")
            issues += 1
        if (repo / "audit").is_dir() and not (repo / ".plans" / "security").is_dir():
            log("  WARN  root audit/ is hidden from agent-docs-viewer (move unfixed/private audit files to gitignored .plans/security/; keep only sanitized public docs in docs/security/)")
            issues += 1

        for rel_claude_cfg in (".claude/settings.json", ".claude/settings.local.json"):
            cfg_path = repo / rel_claude_cfg
            if cfg_path.is_file():
                try:
                    cfg_data = json.loads(cfg_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    cfg_data = None
                if isinstance(cfg_data, dict) and "autoMode" in cfg_data:
                    log(
                        f"  WARN  {rel_claude_cfg} contains 'autoMode', which Claude Code ignores in project files "
                        "(keep autoMode in ~/.claude/settings.json)"
                    )
                    issues += 1

        gi = repo / ".gitignore"
        gi_text = gi.read_text(encoding="utf-8") if gi.is_file() else ""
        if ".plans" in gi_text:
            log("  OK    .plans/ is gitignored")
        else:
            log("  WARN  .plans/ is not in .gitignore")
            issues += 1

        rc, branches_out = run_git(repo, "branch", "--format=%(refname:short)")
        if rc == 0:
            branches = [b for b in branches_out.splitlines() if b]
            if len(branches) > 10:
                log(f"  WARN  {len(branches)} local git branches (consider pruning merged branches)")
                issues += 1
            else:
                log(f"  OK    {len(branches)} local git branch(es)")

    log(f"\nDoctor finished with {issues} warning(s).")
    return 0


# ---------------------------------------------------------------------------
# Daily Briefs (~/code/briefs/docs/YYYY/MM-Month/WNN/YYYY-MM-DD.md)
# ---------------------------------------------------------------------------


def load_brief_state() -> dict:
    if BRIEFS_STATE.is_file():
        return json.loads(BRIEFS_STATE.read_text(encoding="utf-8"))
    return {
        "last_run": None,
        "ignore": list(DEFAULT_BRIEF_IGNORE),
        "repos": {},
    }


def save_brief_state(state: dict) -> None:
    BRIEFS_ROOT.mkdir(parents=True, exist_ok=True)
    BRIEFS_STATE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def brief_target_path(today: dt.date | None = None) -> Path:
    d = today or dt.date.today()
    month_dir = f"{d.month:02d}-{d.strftime('%B')}"
    iso_week = f"W{d.isocalendar().week:02d}"
    return BRIEFS_ROOT / "docs" / f"{d.year}" / month_dir / iso_week / f"{d.isoformat()}.md"


def parse_iso_utc(value: str | None) -> dt.datetime:
    if not value:
        return dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=24)
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def brief_plan_backlog_only(repo: Path, revision: str, commits: list[str]) -> bool:
    subjects = {"docs: add backlog items from brief plan", "docs: add backlog items from morning plan"}
    if not commits or len(commits) >= 20 or any(line.partition(" ")[2] not in subjects for line in commits):
        return False
    try:
        config = tomllib.loads((repo / ".workflow.toml").read_text(encoding="utf-8"))
        backlog = config.get("specs", {}).get("backlog", "BACKLOG.md")
    except (OSError, ValueError, AttributeError):
        return False
    rc, paths = run_git(repo, "log", "--format=", "--name-only", "--no-renames", "--diff-merges=separate", revision)
    return rc == 0 and isinstance(backlog, str) and set(paths.splitlines()) - {""} == {backlog}


def discover_changed_repos(state: dict) -> list[dict]:
    ignore = set(state.get("ignore", DEFAULT_BRIEF_IGNORE))
    since_dt = parse_iso_utc(state.get("last_run"))
    since_ts = since_dt.timestamp()
    since_iso = since_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    saved_repos: dict = state.get("repos", {})

    changed: list[dict] = []
    if not CODE_ROOT.is_dir():
        return changed

    for entry in sorted(CODE_ROOT.iterdir()):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name in ignore:
            continue
        if not (entry / ".git").exists() or not (entry / ".workflow.toml").is_file():
            continue

        rc_head, head_sha = run_git(entry, "rev-parse", "HEAD")
        if rc_head != 0:
            continue
        _, branch = run_git(entry, "branch", "--show-current")

        prev_sha = saved_repos.get(entry.name, {}).get("last_sha")
        commits: list[str] = []
        diff_stat = ""
        revision = f"--since={since_iso}"

        if prev_sha and prev_sha != head_sha:
            rc_anc, _ = run_git(entry, "merge-base", "--is-ancestor", prev_sha, head_sha)
            if rc_anc == 0:
                revision = f"{prev_sha}..{head_sha}"
                _, log_out = run_git(entry, "log", "--oneline", "-n", "20", revision)
                commits = [line for line in log_out.splitlines() if line]
                _, diff_stat = run_git(entry, "diff", "--stat", f"{prev_sha}..{head_sha}")
            else:
                _, log_out = run_git(entry, "log", "--oneline", "-n", "20", revision)
                commits = [line for line in log_out.splitlines() if line]
        elif not prev_sha:
            _, log_out = run_git(entry, "log", "--oneline", "-n", "20", revision)
            commits = [line for line in log_out.splitlines() if line]
            if commits:
                _, diff_stat = run_git(entry, "log", "--stat", "--format=%h %s", "-n", "5", f"--since={since_iso}")

        if brief_plan_backlog_only(entry, revision, commits):
            commits = []
            diff_stat = ""

        # Dirty working-tree files modified after since_ts (or any staged/unstaged changes)
        _, status_out = run_git(entry, "status", "--porcelain")
        dirty_files: list[str] = []
        recent_dirty = False
        for line in status_out.splitlines():
            if not line:
                continue
            rel_file = line[3:].strip().split(" -> ")[-1]
            dirty_files.append(line)
            fpath = entry / rel_file
            try:
                if fpath.exists() and fpath.stat().st_mtime > since_ts:
                    recent_dirty = True
            except OSError:
                pass

        # Active local plans modified since last run
        active_plans: list[str] = []
        plans_dir = entry / ".plans"
        if plans_dir.is_dir():
            for p in sorted(plans_dir.rglob("*.md")):
                try:
                    if p.stat().st_mtime > since_ts:
                        active_plans.append(str(p.relative_to(entry)))
                except OSError:
                    pass

        if commits or recent_dirty or active_plans:
            changed.append(
                {
                    "name": entry.name,
                    "path": str(entry),
                    "branch": branch or "(detached)",
                    "head_sha": head_sha,
                    "prev_sha": prev_sha,
                    "commits": commits,
                    "diff_stat": diff_stat,
                    "dirty_files": dirty_files[:30],
                    "active_plans": active_plans,
                }
            )
    return changed


def latest_activity_timestamp(changed: list[dict]) -> tuple[float, str]:
    """Return (newest_unix_ts, label) across commits, dirty files, and .plans/."""
    newest_ts = 0.0
    newest_label = ""
    for repo in changed:
        rpath = Path(repo["path"])
        name = repo["name"]
        rc, ct = run_git(rpath, "log", "-1", "--format=%ct")
        if rc == 0 and ct.isdigit():
            ts = float(ct)
            if ts > newest_ts:
                newest_ts = ts
                newest_label = f"{name} (commit)"

        _, status_out = run_git(rpath, "status", "--porcelain", "-uall")
        for line in status_out.splitlines():
            if not line:
                continue
            rel = line[3:].strip().split(" -> ")[-1]
            fpath = rpath / rel
            try:
                if fpath.exists():
                    ts = fpath.stat().st_mtime
                    if ts > newest_ts:
                        newest_ts = ts
                        newest_label = f"{name}/{rel}"
            except OSError:
                pass

        for plan_rel in repo.get("active_plans", []):
            ppath = rpath / plan_rel
            try:
                if ppath.exists():
                    ts = ppath.stat().st_mtime
                    if ts > newest_ts:
                        newest_ts = ts
                        newest_label = f"{name}/{plan_rel}"
            except OSError:
                pass

    return newest_ts, newest_label


def classify_brief_error(output: str, returncode: int | None, timed_out: bool) -> tuple[str, str]:
    """Return (short_reason, action_hint) for a failed brief run."""
    low = output.lower()
    if timed_out:
        return (
            "Run timed out",
            "Check network/harness health and re-run `wf brief --run` (or let tomorrow's timer catch up).",
        )
    auth_markers = (
        "oauth",
        "unauthorized",
        "401",
        "authentication",
        "not logged in",
        "please log in",
        "token expired",
        "expired token",
        "invalid_grant",
        "re-authenticate",
        "credentials",
        "login required",
    )
    if any(m in low for m in auth_markers):
        return (
            f"OAuth / authentication failure (exit {returncode})",
            "Refresh your login on this VM (run `claude` interactively, or `codex login` if using Codex), then run `wf brief --run`.",
        )
    quota_markers = ("rate limit", "429", "usage limit", "quota", "limit reached", "overloaded")
    if any(m in low for m in quota_markers):
        return (
            f"Usage or rate limit reached (exit {returncode})",
            "No changes were marked done; the next scheduled run will pick up once quota resets.",
        )
    if returncode == 0:
        return (
            "Harness exited without writing the brief file",
            "Check `journalctl --user -u wf-daily-brief.service -n 50` and re-run `wf brief --run`.",
        )
    return (
        f"Harness exited with code {returncode}",
        "Check `journalctl --user -u wf-daily-brief.service -n 50` and re-run `wf brief --run`.",
    )


def redact_excerpt(text: str, max_lines: int = 20) -> str:
    cleaned = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1[REDACTED]", text)
    cleaned = re.sub(r"\bsk-[A-Za-z0-9_\-]{12,}\b", "[REDACTED]", cleaned)
    lines = [line.rstrip() for line in cleaned.strip().splitlines() if line.strip()]
    if not lines:
        return "(no output captured)"
    return "\n".join(lines[-max_lines:])


def write_brief_failure(
    target: Path,
    harness: str,
    model: str,
    changed: list[dict],
    reason: str,
    action: str,
    output: str,
) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    now_local = dt.datetime.now()
    today_str = now_local.date().isoformat()
    time_str = now_local.strftime("%H:%M")
    repos_md = "\n".join(f"- `{r['name']}` (`{r['branch']}`)" for r in changed)
    excerpt = redact_excerpt(output)

    if target.is_file() and target.stat().st_size > 0 and not target.read_text(encoding="utf-8", errors="replace").startswith("# Daily Brief Failed"):
        section = (
            f"\n\n## Run Error ({time_str})\n\n"
            f"- **Harness:** `{harness}` (`{model}`)\n"
            f"- **Reason:** {reason}\n"
            f"- **Next step:** {action}\n"
            f"- **State:** `.state.json` was not advanced, so unchanged work will be included next time.\n\n"
            f"```text\n{excerpt}\n```\n"
        )
        with target.open("a", encoding="utf-8") as f:
            f.write(section)
    else:
        body = (
            f"# Daily Brief Failed ({today_str})\n\n"
            f"- **Time:** {time_str}\n"
            f"- **Harness:** `{harness}` (`{model}`)\n"
            f"- **Reason:** {reason}\n"
            f"- **Next step:** {action}\n"
            f"- **State:** `.state.json` was not advanced, so all pending changes will be included once resolved.\n\n"
            f"## Changed Repos Waiting for Brief\n\n"
            f"{repos_md}\n\n"
            f"## Error Excerpt\n\n"
            f"```text\n{excerpt}\n```\n"
        )
        target.write_text(body, encoding="utf-8")


def brief_open_findings_path() -> Path:
    return BRIEFS_ROOT / "docs" / "open-findings.md"


def init_briefs_dir() -> None:
    BRIEFS_ROOT.mkdir(parents=True, exist_ok=True)
    (BRIEFS_ROOT / "docs").mkdir(parents=True, exist_ok=True)
    readme = BRIEFS_ROOT / "README.md"
    if not readme.exists():
        readme.write_text(
            "# Daily Briefs\n\n"
            "End-of-day research briefs generated across active projects under `~/code`.\n"
            "Browse by Year -> Month -> ISO Week under `docs/`.\n",
            encoding="utf-8",
        )
    open_findings = brief_open_findings_path()
    if not open_findings.exists():
        open_findings.write_text(
            "# Open Debrief Findings\n\n"
            "Short-lived triage inbox for unaddressed findings from nightly briefs (cap: ~20 items, ~80 lines).\n"
            "Remove findings once they move to the cross-repo plan or a repo backlog, or are closed.\n",
            encoding="utf-8",
        )
    if not BRIEFS_STATE.exists():
        save_brief_state(load_brief_state())


def cmd_brief(args: argparse.Namespace) -> int:
    if not BRIEF_MARKER.is_file():
        log(f"BRIEF_DISABLED: daily briefs are off on this machine (to enable: touch {BRIEF_MARKER})")
        return 0

    if args.init:
        init_briefs_dir()
        log(f"Initialized {BRIEFS_ROOT} (state: {BRIEFS_STATE})")
        return 0

    init_briefs_dir()
    state = load_brief_state()

    if args.mark_done:
        now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        ignore = set(state.get("ignore", DEFAULT_BRIEF_IGNORE))
        repos = state.setdefault("repos", {})
        for entry in sorted(CODE_ROOT.iterdir()):
            if not entry.is_dir() or entry.name.startswith(".") or entry.name in ignore:
                continue
            if not (entry / ".git").exists() or not (entry / ".workflow.toml").is_file():
                continue
            rc, sha = run_git(entry, "rev-parse", "HEAD")
            _, branch = run_git(entry, "branch", "--show-current")
            if rc == 0:
                repos[entry.name] = {"last_sha": sha, "last_branch": branch}
        state["last_run"] = now_iso
        save_brief_state(state)
        log(f"Updated {BRIEFS_STATE} (last_run={now_iso}, tracked {len(repos)} repo(s)).")
        return 0

    changed = discover_changed_repos(state)
    target = brief_target_path()
    open_findings = brief_open_findings_path()

    if args.context:
        if not changed:
            log("NO_CHANGES")
            return 0
        log(f"Last run: {state.get('last_run') or 'never (defaulting to last 24h)'}")
        log(f"Target brief path: {target}")
        log(f"Open findings path: {open_findings}")
        log(f"Changed repos ({len(changed)}):")
        for r in changed:
            log(f"\n## {r['name']} (branch: {r['branch']}, head: {r['head_sha'][:8]})")
            if r["commits"]:
                log("Commits since last brief:")
                for c in r["commits"]:
                    log(f"  - {c}")
            if r["diff_stat"]:
                log("Diff stat:")
                for line in r["diff_stat"].splitlines()[:20]:
                    log(f"  {line}")
            if r["dirty_files"]:
                log("Working tree changes:")
                for df in r["dirty_files"]:
                    log(f"  {df}")
            if r["active_plans"]:
                log("Recently updated .plans/: " + ", ".join(r["active_plans"]))
        doctor_warnings = [msg for level, msg in collect_global_doctor_results() if level == "WARN"]
        if doctor_warnings:
            log(f"\n## Global wf doctor warnings ({len(doctor_warnings)})")
            for warning in doctor_warnings:
                log(f"  - {warning}")
        return 0

    if args.run:
        lock_path = Path(tempfile.gettempdir()) / "wf-brief.lock"
        lock_file = lock_path.open("w", encoding="utf-8")
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log(f"Another wf brief run is already active ({lock_path}). Skipping.")
            lock_file.close()
            return 0

        try:
            if not changed:
                log("No repos changed since last brief. Skipping run (0 tokens spent).")
                return 0

            min_idle = args.min_idle_minutes
            max_idle_days = args.max_idle_days
            if min_idle > 0 or max_idle_days > 0:
                latest_ts, latest_label = latest_activity_timestamp(changed)
                idle_sec = time.time() - latest_ts
                if min_idle > 0 and latest_ts > 0 and idle_sec < min_idle * 60:
                    mins = max(0, int(idle_sec // 60))
                    log(
                        f"Recent activity in {latest_label} ({mins}m ago < {min_idle}m idle guard). "
                        "Deferring brief (0 tokens spent)."
                    )
                    return 0
                if max_idle_days > 0 and latest_ts > 0 and idle_sec > max_idle_days * 86400:
                    log(
                        f"No recent activity (latest: {latest_label}, {idle_sec / 86400:.1f}d ago > {max_idle_days}d max-idle guard). "
                        "Skipping brief (0 tokens spent)."
                    )
                    return 0

            model = args.model
            effort = getattr(args, "effort", None)
            if args.harness == "claude":
                model = model or "opus"
                effort = effort or "high"
                base_model = model
            elif args.harness == "codex":
                base_model = model or "Codex configured default"
            else:
                sys.exit(f"Unsupported harness: {args.harness}")

            reported_model = f"{base_model} ({effort})" if effort else base_model
            prompt = (
                "Follow the daily-brief skill strictly. Run `wf brief --context`, "
                "inspect only the changed repos within the 16-file / 2-search cap "
                "(use read-only `git -C <repo-name> diff` / `git -C <repo-name> show` from ~/code, "
                "for example `git -C rifferr show HEAD`, to inspect actual diffs), "
                "perform a lightweight read-only audit of today's diffs (checking for subtle logic bugs, "
                "concurrency/state-machine edge cases, N+1 queries or blocking sync I/O, missing guards/tests, "
                "and doc/config mismatches, especially on standalone commits outside a cycle audit), "
                f"write a plain-language brief (under 200 lines, junior-dev readable, including `- **Model:** {args.harness} / {reported_model}` near the top) to {target}, "
                f"update the bounded open-findings inbox at {open_findings}, "
                "use that inbox as the only carry-over and skip older brief files and plan prompts, "
                "and finish by running `wf brief --mark-done`. Never edit project code. "
                f"Turn budget ({args.max_turns} max): Batch read-only checks, several independent "
                "`git` commands or file reads per turn; stop investigating by about two-thirds of the budget "
                "and keep the last turns for writing both files and `wf brief --mark-done`; "
                "after `--mark-done`, reply with a short summary and no more tool calls."
            )
            if args.harness == "claude":
                cmd = [
                    "claude",
                    "-p",
                    prompt,
                    "--max-turns",
                    str(args.max_turns),
                    "--model",
                    model,
                    "--effort",
                    effort,
                    "--allowedTools",
                    brief_claude_allowed_tools(changed),
                ]
            else:
                cmd = ["codex", "exec", "--cd", str(CODE_ROOT)]
                if model:
                    cmd.extend(["--model", model])
                if effort:
                    cmd.extend(["-c", f"model_reasoning_effort={effort}"])
                cmd.append(prompt)

            if args.dry_run:
                log(f"[DRY RUN] Would run ({args.harness}) for {len(changed)} changed repo(s): {', '.join(r['name'] for r in changed)}")
                log(f"[DRY RUN] Target: {target}")
                log(f"[DRY RUN] Model: {reported_model}")
                log(f"[DRY RUN] Timeout: {args.timeout_minutes}m")
                log(f"[DRY RUN] Command: {' '.join(cmd[:8])} ...")
                return 0

            target.parent.mkdir(parents=True, exist_ok=True)
            pre_mtime = target.stat().st_mtime if target.is_file() else 0.0
            pre_last_run = state.get("last_run")
            log("Running: " + " ".join(cmd[:6]) + " ...")
            try:
                proc = subprocess.run(
                    cmd,
                    cwd=str(CODE_ROOT),
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=args.timeout_minutes * 60,
                )
                combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
                if combined:
                    print(combined)
                post_mtime = target.stat().st_mtime if target.is_file() else 0.0
                wrote_brief = target.is_file() and post_mtime > pre_mtime and target.stat().st_size > 0
                if wrote_brief and load_brief_state().get("last_run") != pre_last_run:
                    # The brief and `--mark-done` finished; a non-zero exit here is a late
                    # error such as `--max-turns` on the closing reply, so keep the brief clean.
                    if proc.returncode != 0:
                        log(f"Harness exited with code {proc.returncode} after writing the brief and running --mark-done; treating as success.")
                    return 0
                if proc.returncode != 0 or not wrote_brief:
                    reason, action = classify_brief_error(combined, proc.returncode, timed_out=False)
                    write_brief_failure(target, args.harness, reported_model, changed, reason, action, combined)
                    log(f"Recorded failure notice in {target} ({reason}).")
                    return proc.returncode if proc.returncode != 0 else 1
                return 0
            except subprocess.TimeoutExpired as exc:
                out = (exc.stdout or b"") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
                err = (exc.stderr or b"") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
                if isinstance(out, bytes):
                    out = out.decode("utf-8", errors="replace")
                if isinstance(err, bytes):
                    err = err.decode("utf-8", errors="replace")
                combined = (out + "\n" + err).strip()
                reason, action = classify_brief_error(combined, None, timed_out=True)
                write_brief_failure(target, args.harness, reported_model, changed, f"Timed out after {args.timeout_minutes}m", action, combined)
                log(f"wf brief timed out after {args.timeout_minutes} minute(s); recorded notice in {target}.")
                return 124
        finally:
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            finally:
                lock_file.close()

    sys.exit("Specify one of --init, --context, --mark-done, or --run.")


# ---------------------------------------------------------------------------
# Model Hints and Next-Step Bookmarks
# ---------------------------------------------------------------------------

def cmd_models(args: argparse.Namespace) -> int:
    if args.hint is not None:
        model, _ = split_model_and_plan(args.hint)
        print(resolve_model_hint(model, args.tier or "standard"))
    elif args.tier:
        print(MODEL_HINTS[args.tier])
    else:
        for tier, hint in MODEL_HINTS.items():
            print(f"{tier.capitalize()}: {hint}")
    return 0


NEXT_BULLET_RE = re.compile(r"^\s*-\s+\*\*([^*:]+?):?\*\*:?\s*(.*)$")
CYCLE_PR_RE = re.compile(r"^###\s+PR\s+(\d+)\s+[—–-]\s+(.+?)\s*$")
NEXT_SKIP_REPOS = {"briefs"}


def parse_bullet_fields(text: str) -> dict[str, str]:
    """Parse `- **Key:** value` markdown bullets into a lowercase-key dict."""
    fields: dict[str, str] = {}
    for line in text.splitlines():
        m = NEXT_BULLET_RE.match(line)
        if not m:
            continue
        key = m.group(1).strip().lower()
        val = m.group(2).strip()
        if key not in fields:
            fields[key] = val
    return fields


def split_model_and_plan(raw: str) -> tuple[str, str]:
    """Split '<Model> | /plan: Yes/No' or '<Model> | Yes/No' into (model, plan_mode)."""
    if not raw:
        return "", ""
    parts = [p.strip() for p in raw.split("|", 1)]
    model = parts[0].strip("* ")
    plan_mode = ""
    if len(parts) > 1:
        pm = re.sub(r"^\s*/?plan\s*:?\s*", "", parts[1], flags=re.IGNORECASE).strip("* ")
        if pm.lower().startswith("yes"):
            plan_mode = "Yes"
        elif pm.lower().startswith("no"):
            plan_mode = "No"
        else:
            plan_mode = pm
    return model, plan_mode


def parse_cycle_current(path: Path) -> list[dict]:
    """Parse PR blocks from .plans/cycle-current.md."""
    text = path.read_text(encoding="utf-8", errors="replace")
    prs: list[dict] = []
    current: dict | None = None

    for line in text.splitlines():
        hdr = CYCLE_PR_RE.match(line)
        if hdr:
            if current is not None:
                prs.append(current)
            current = {
                "number": int(hdr.group(1)),
                "title": hdr.group(2).strip(),
                "status": "todo",
                "branch": "",
                "model": "",
                "plan_mode": "",
                "resume": "",
            }
            continue
        if current is None:
            continue
        m = NEXT_BULLET_RE.match(line)
        if not m:
            continue
        key = m.group(1).strip().lower()
        val = m.group(2).strip()
        if key == "status":
            current["status"] = val.lower().split()[0] if val else "todo"
        elif key == "branch":
            current["branch"] = val.strip("`")
        elif "model" in key:
            model, plan_mode = split_model_and_plan(val)
            current["model"] = model
            current["plan_mode"] = plan_mode
        elif key == "resume":
            current["resume"] = val

    if current is not None:
        prs.append(current)
    return prs


def is_meaningful_value(val: str) -> bool:
    return bool(val) and val.strip().lower() not in ("none", "-", "n/a", "nil")


def latest_git_commit_ts(repo: Path) -> float:
    rc, out = run_git(repo, "log", "-1", "--format=%ct")
    if rc == 0 and out.isdigit():
        return float(out)
    return 0.0


def inspect_repo_next(repo: Path) -> dict:
    """Inspect a git repo and resolve its next workflow step (0 tokens)."""
    _, branch = run_git(repo, "branch", "--show-current")
    _, head_sha = run_git(repo, "rev-parse", "--short", "HEAD")
    _, status_out = run_git(repo, "status", "--porcelain")
    dirty_lines = [line for line in status_out.splitlines() if line.strip()]
    dirty_count = len(dirty_lines)

    info: dict = {
        "repo": repo.name,
        "path": str(repo),
        "branch": branch or "(detached)",
        "head_sha": head_sha,
        "dirty_count": dirty_count,
        "status": "idle",
        "source": "none",
        "updated": "",
        "last_completed": "",
        "next_skill": "",
        "model": "",
        "plan_mode": "",
        "prompt": "",
        "read_first": "",
        "waiting_on": "",
        "warnings": [],
        "activity_ts": latest_git_commit_ts(repo),
    }

    plans_dir = repo / ".plans"
    next_md = plans_dir / "next.md"
    handoff_md = plans_dir / "handoff.md"
    cycle_md = plans_dir / "cycle-current.md"
    cycle_prs = parse_cycle_current(cycle_md) if cycle_md.is_file() else []

    if next_md.is_file():
        fields = parse_bullet_fields(next_md.read_text(encoding="utf-8", errors="replace"))
        info["status"] = "active"
        info["source"] = ".plans/next.md"
        info["updated"] = fields.get("updated", "")
        info["last_completed"] = fields.get("last completed", "")
        info["next_skill"] = fields.get("next skill", "")
        info["model"] = fields.get("model", "")
        info["plan_mode"] = fields.get("plan mode", "")
        info["prompt"] = fields.get("prompt", "")
        read_first = fields.get("read first", "")
        waiting_on = fields.get("waiting on", "")
        info["read_first"] = read_first if is_meaningful_value(read_first) else ""
        info["waiting_on"] = waiting_on if is_meaningful_value(waiting_on) else ""
        try:
            info["activity_ts"] = max(info["activity_ts"], next_md.stat().st_mtime)
        except OSError:
            pass

        # Cross-check against cycle-current.md for stale PR references.
        if cycle_prs and info["prompt"]:
            pr_ref = re.search(r"\bPR\s+(\d+)\b", info["prompt"], flags=re.IGNORECASE)
            if pr_ref:
                pr_num = int(pr_ref.group(1))
                for pr in cycle_prs:
                    if pr["number"] == pr_num and pr["status"] == "done":
                        info["warnings"].append(
                            f"Stale bookmark? PR {pr_num} is already marked done in .plans/cycle-current.md."
                        )
                        break
        return info

    if handoff_md.is_file():
        fields = parse_bullet_fields(handoff_md.read_text(encoding="utf-8", errors="replace"))
        model, plan_mode = split_model_and_plan(fields.get("recommended next chat", ""))
        paused_pr = next((p for p in cycle_prs if p["status"] in ("paused", "in-progress")), None)
        info["status"] = "active"
        info["source"] = ".plans/handoff.md"
        info["updated"] = fields.get("date & branch", "")
        info["last_completed"] = fields.get("goal", "Paused task (see .plans/handoff.md)")
        info["next_skill"] = "pr-implement" if paused_pr else "handoff"
        info["model"] = model
        info["plan_mode"] = plan_mode
        info["prompt"] = "Resume from .plans/handoff.md (and .plans/cycle-current.md if present). Follow AGENTS.md."
        info["read_first"] = ".plans/handoff.md"
        try:
            info["activity_ts"] = max(info["activity_ts"], handoff_md.stat().st_mtime)
        except OSError:
            pass
        return info

    if cycle_prs:
        done_count = sum(1 for p in cycle_prs if p["status"] == "done")
        target_pr = next((p for p in cycle_prs if p["status"] in ("paused", "in-progress")), None)
        if target_pr is None:
            target_pr = next((p for p in cycle_prs if p["status"] == "todo"), None)

        info["status"] = "active"
        info["source"] = ".plans/cycle-current.md"
        try:
            info["activity_ts"] = max(info["activity_ts"], cycle_md.stat().st_mtime)
        except OSError:
            pass

        if target_pr is not None:
            state_note = (
                f"PR {target_pr['number']} is {target_pr['status']}"
                if target_pr["status"] in ("paused", "in-progress")
                else f"{done_count}/{len(cycle_prs)} PRs done"
            )
            info["last_completed"] = state_note
            info["next_skill"] = "pr-implement"
            info["model"] = target_pr["model"]
            info["plan_mode"] = target_pr["plan_mode"]
            info["prompt"] = (
                f"Use the pr-implement skill on PR {target_pr['number']} "
                f"({target_pr['title']}) from .plans/cycle-current.md."
            )
            info["read_first"] = ".plans/cycle-current.md"
            return info

        # All PRs in cycle-current.md are done -> Cooldown gate.
        audits_dir = plans_dir / "audits"
        audits = sorted(audits_dir.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True) if audits_dir.is_dir() else []
        info["last_completed"] = f"All {len(cycle_prs)} cycle PRs done"
        if not audits:
            info["next_skill"] = "slop-audit"
            info["model"] = MODEL_HINTS["deep"]
            info["plan_mode"] = "No"
            info["prompt"] = "Use the slop-audit skill on the current cycle in .plans/cycle-current.md."
            info["read_first"] = ".plans/cycle-current.md"
        else:
            rel_audit = str(audits[0].relative_to(repo))
            info["next_skill"] = "retro"
            info["model"] = MODEL_HINTS["standard"]
            info["plan_mode"] = "No"
            info["prompt"] = "Use the retro skill to close the current cycle in .plans/cycle-current.md."
            info["read_first"] = f"{rel_audit}, .plans/cycle-current.md"
        return info

    # Fallback: dirty working tree or active feature branch.
    default_branches = {"dev", "main", "master", "testing", ""}
    if dirty_count > 0 or branch not in default_branches:
        bits = []
        if branch not in default_branches:
            bits.append(f"on branch '{branch}'")
        if dirty_count > 0:
            bits.append(f"{dirty_count} uncommitted file(s)")
        info["status"] = "active"
        info["source"] = "git"
        info["last_completed"] = ", ".join(bits)
        info["next_skill"] = "none"
        info["prompt"] = "Review uncommitted changes / branch state and decide whether to continue, handoff, or merge."
        for line in dirty_lines:
            rel = line[3:].strip().split(" -> ")[-1]
            fpath = repo / rel
            try:
                if fpath.exists():
                    info["activity_ts"] = max(info["activity_ts"], fpath.stat().st_mtime)
            except OSError:
                pass
        return info

    return info


def resolve_model_hint(model: str, fallback_tier: str) -> str:
    """Resolve an older hint to the shared model choices."""
    hint = model.lower()
    if all(label in hint for label in ("claude code:", "codex:", "antigravity:")):
        return model

    if re.search(r"\b(fable|opus|astra|carbon)\b", hint):
        return MODEL_HINTS["deep"]
    if re.search(r"\b(sonnet|sol|neon)\b", hint):
        return MODEL_HINTS["standard"]
    if re.search(r"\b(haiku|luna|hydrogen)\b", hint):
        return MODEL_HINTS["light"]
    return MODEL_HINTS[fallback_tier]


def supplemental_model_options(info: dict) -> str:
    skill = info["next_skill"]
    if skill in ("", "none"):
        return ""
    if skill in ("brainstorm", "grill", "slop-audit", "security-audit"):
        fallback_tier = "deep"
    else:
        fallback_tier = "standard"
    choices = resolve_model_hint(info["model"], fallback_tier)
    return choices if choices != info["model"] else ""


def format_repo_next(info: dict) -> str:
    dirty_label = f"{info['dirty_count']} dirty" if info["dirty_count"] else "clean"
    if info["status"] == "idle":
        return f"{info['repo']} (branch: {info['branch']}, {dirty_label}) — no saved next step."

    lines = [f"{info['repo']} (branch: {info['branch']}, {dirty_label}) [source: {info['source']}]"]
    if info["updated"]:
        lines.append(f"  Updated: {info['updated']}")
    if info["last_completed"]:
        lines.append(f"  Last:    {info['last_completed']}")
    if info["next_skill"] and info["next_skill"] != "none":
        lines.append(f"  Skill:   {info['next_skill']}")
    if info["model"] or info["plan_mode"]:
        model_str = info["model"] or "(not specified)"
        plan_str = info["plan_mode"] or "No"
        lines.append(f"  Model:   {model_str} | /plan: {plan_str}")
    if options := supplemental_model_options(info):
        lines.append(f"  Options: {options}")
    if info["prompt"]:
        # Suffix lets the agent receiving the pasted prompt check its model and plan mode.
        expected = f" Expected: {info['model']} | Plan mode: {info['plan_mode'] or 'No'}" if info["model"] else ""
        # /plan enters plan mode in Claude Code, Codex, and Antigravity alike.
        plan = "/plan " if info["plan_mode"].lower().startswith("yes") else ""
        lines.append(f"  Prompt:  {plan}{info['prompt']}{expected}")
    if info["read_first"]:
        lines.append(f"  Read:    {info['read_first']}")
    if info["waiting_on"]:
        lines.append(f"  Waiting: {info['waiting_on']}")
    for warn in info["warnings"]:
        lines.append(f"  WARN:    {warn}")
    return "\n".join(lines)


def resolve_git_toplevel(path: Path) -> Path | None:
    rc, out = run_git(path, "rev-parse", "--show-toplevel")
    if rc == 0 and out:
        return Path(out).resolve()
    return None


def find_child_git_repos(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    repos: list[Path] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name in NEXT_SKIP_REPOS:
            continue
        if (entry / ".git").exists():
            repos.append(entry)
    return repos


def cmd_next(args: argparse.Namespace) -> int:
    scan_all = args.all
    target_repos: list[Path] = []

    if args.dir and not scan_all:
        raw_dir = Path(args.dir).expanduser().resolve()
        if not raw_dir.is_dir():
            sys.exit(f"Directory not found: {raw_dir}")
        top = resolve_git_toplevel(raw_dir)
        if top:
            target_repos = [top]
        else:
            target_repos = find_child_git_repos(raw_dir)
            scan_all = True
    elif scan_all:
        root = Path(args.dir).expanduser().resolve() if args.dir else CODE_ROOT
        target_repos = find_child_git_repos(root)
    else:
        cwd = Path.cwd().resolve()
        top = resolve_git_toplevel(cwd)
        if top:
            target_repos = [top]
        else:
            children = find_child_git_repos(cwd)
            target_repos = children if children else find_child_git_repos(CODE_ROOT)
            scan_all = True

    results = [inspect_repo_next(repo) for repo in target_repos]

    if args.json:
        for info in results:
            info["model_options"] = supplemental_model_options(info)
        if not scan_all and len(results) == 1:
            print(json.dumps(results[0], indent=2))
        else:
            results_sorted = sorted(
                results,
                key=lambda r: (0 if r["status"] == "active" else 1, -r["activity_ts"], r["repo"]),
            )
            print(json.dumps(results_sorted, indent=2))
        return 0

    if not scan_all and len(results) == 1:
        log(format_repo_next(results[0]))
        return 0

    active = sorted(
        (r for r in results if r["status"] == "active"),
        key=lambda r: (-r["activity_ts"], r["repo"]),
    )
    idle = [r for r in results if r["status"] == "idle"]

    if not active:
        log(f"All caught up — no active next steps across {len(results)} repo(s).")
        return 0

    for idx, item in enumerate(active):
        if idx > 0:
            log("")
        log(format_repo_next(item))
    if idle:
        log(f"\n({len(idle)} other repo(s) idle: {', '.join(r['repo'] for r in idle)})")
    return 0


# ---------------------------------------------------------------------------
# Overnight Runs
# ---------------------------------------------------------------------------

OVERNIGHT_SESSIONS_PER_PR = 3
# Harness -> its command. Antigravity only audits: its print mode can write files, but
# it got stuck on branch, commit and merge steps, and its auto mode depends on the account.
OVERNIGHT_BINARIES = {"claude": "claude", "codex": "codex", "antigravity": "agy"}
# Set by the Claude Code session that starts a run; a new session must not think it is nested.
CLAUDE_SESSION_ENV = {
    "AI_AGENT", "CLAUDECODE", "CLAUDE_EFFORT", "CLAUDE_PID", "CLAUDE_CODE_CHILD_NOTES_DIR",
    "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_EXECPATH",
    "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_CODE_SESSION_ATTENDED",
    "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_STARTER_READS_FOLDER_SETTINGS",
}
OVERNIGHT_RULES = """\
This is an unattended overnight run started by `wf overnight`. Nobody can answer
questions until morning. These rules win over any skill or rule that says to
pause, ask, or wait for confirmation:
- The user approved this model, effort and Plan mode for the whole run. Skip the
  model check and never wait for a switch.
- Where the plan says `/plan` Yes, write the plan to `.plans/overnight/plan-pr-<N>.md`,
  check it against the spec yourself, then implement it.
- When something is unclear, follow the spec and the cycle plan, then take the
  smallest choice that is easy to undo. Add one line per such choice to
  `.plans/overnight/decisions.md`: the PR, the question, what you chose and why.
- Stop only when going on could lose data, weaken security, contradict an approved
  spec, or needs something only the user has. Then write the question and the
  options to `.plans/overnight/BLOCKED.md`, fill in the PR's `Resume:` line, commit
  finished work on the PR's branch, and end the session.
- Never push, never touch `main` or `testing`, never release, and never delete
  data, volumes, stashes or branches you did not create.
- Do not rebuild or restart the app's containers after merging. The user does that
  in the morning. A build that the PR's own checklist asks for is fine.
- Never skip, weaken or delete a test or a hook to get a check to pass.
- Wait for background work to finish before you end. The PR counts as finished only
  when its checks pass, it is merged into `dev`, its status is `done`, `dev` is
  checked out and `git status` is clean.
- Do only this one task. The runner starts a fresh session for the next one."""


def overnight_command(harness: str, prompt: str, repo: Path, model: str | None, effort: str) -> list[str]:
    if harness == "codex":
        # Without a model, Codex uses the one in its own config.
        return [
            "codex", "exec", "--cd", str(repo), "--approve-for-me", *(["--model", model] if model else []),
            "-c", f"model_reasoning_effort={effort}", prompt,
        ]
    if harness == "antigravity":
        return ["agy", "-p", prompt, "--mode", "accept-edits", "--model", "gemini-4-carbon-high", "--output-format", "json"]
    return [
        "claude", "-p", prompt, "--model", model or "opus", "--effort", effort,
        "--permission-mode", "auto", "--output-format", "json",
        "--disallowedTools", "Bash(git push)", "Bash(git push *)", "AskUserQuestion",
    ]


def overnight_env(repo: Path) -> dict[str, str]:
    """The child environment: not nested in this session, and unable to push."""
    env = {k: v for k, v in os.environ.items() if k not in CLAUDE_SESSION_ENV}
    _, remotes = run_git(repo, "remote")
    pairs = [(f"remote.{name}.pushurl", "/dev/null/push-disabled-by-wf-overnight") for name in remotes.split()]
    start = int(env.get("GIT_CONFIG_COUNT", "0"))
    for i, (key, value) in enumerate(pairs, start):
        env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = key, value
    env["GIT_CONFIG_COUNT"] = str(start + len(pairs))
    return env


def run_with_timeout(cmd: list[str] | str, repo: Path, env: dict[str, str], minutes: float) -> tuple[int | None, str]:
    """(exit code, output). None = stopped for taking too long, with everything it started."""
    proc = subprocess.Popen(
        cmd, cwd=repo, env=env, shell=isinstance(cmd, str), stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True,
    )
    try:
        out, _ = proc.communicate(timeout=minutes * 60)
        return proc.returncode, out
    except BaseException as exc:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, _ = proc.communicate()
        if isinstance(exc, subprocess.TimeoutExpired):
            return None, out
        raise


def overnight_result(out: str) -> dict:
    """The result object in Claude's or Antigravity's JSON output, whatever is printed around it."""
    for m in re.finditer(r'\[?\{"', out):
        try:
            data, _ = json.JSONDecoder().raw_decode(out[m.start():])
        except ValueError:
            continue
        last = data[-1] if isinstance(data, list) else data
        if isinstance(last, dict) and "is_error" in last:
            return last
        if isinstance(last, dict) and "conversation_id" in last:
            return {"is_error": last.get("status") != "SUCCESS", "result": last.get("response") or last.get("error"), "session_id": last["conversation_id"]}
    return {}


def overnight_pr_problem(repo: Path, number: int) -> str | None:
    """Why a PR doesn't count as finished, or None when it does."""
    pr = next((p for p in parse_cycle_current(repo / ".plans" / "cycle-current.md") if p["number"] == number), None)
    if pr is None:
        return f"PR {number} is gone from .plans/cycle-current.md"
    if pr["status"] != "done":
        return f"PR {number} is still '{pr['status']}'"
    _, branch = run_git(repo, "branch", "--show-current")
    if branch != "dev":
        return f"PR {number} is marked done, but '{branch}' is checked out instead of dev"
    if run_git(repo, "status", "--porcelain")[1]:
        return f"PR {number} is marked done, but there are uncommitted changes"
    _, unmerged = run_git(repo, "branch", "--no-merged", "dev", "--format=%(refname:short)")
    if pr["branch"] in unmerged.split():
        return f"PR {number} is marked done, but {pr['branch']} isn't merged into dev"
    return None


def cmd_overnight(args: argparse.Namespace) -> int:
    args.audit = [h for h in args.audit.split(",") if h]
    if args.audit == ["other"]:
        args.audit = ["claude" if args.harness == "codex" else "codex"]
    if unknown := set(args.audit) - set(OVERNIGHT_BINARIES):
        sys.exit(f"Unknown audit harness: {', '.join(sorted(unknown))}. Choose from {', '.join(OVERNIGHT_BINARIES)}.")
    repo = resolve_git_toplevel(Path(args.dir or "."))
    cycle = repo / ".plans" / "cycle-current.md" if repo else None
    if repo is None or cycle is None or not cycle.is_file() or not (repo / ".workflow.toml").is_file():
        sys.exit("wf overnight needs a workflow repo with .plans/cycle-current.md.")
    prs = [p for p in parse_cycle_current(cycle) if args.until is None or p["number"] <= args.until]
    todo = [p for p in prs if p["status"] != "done"]
    if not todo and not args.audit:
        log("Nothing to do: every PR in range is done.")
        return 0

    folder = repo / ".plans" / "overnight"
    blocked, stop, report = folder / "BLOCKED.md", folder / "STOP", folder / "report.md"
    if blocked.is_file():
        sys.exit(f"The last run is waiting for an answer in {blocked}. Settle it, delete the file, and start again.")
    _, branch = run_git(repo, "branch", "--show-current")
    # A stopped run may be picked up on the branch of the PR it was on.
    if not (todo and branch == todo[0]["branch"]):
        if branch != "dev":
            sys.exit(f"Check out dev first (now on '{branch}').")
        if run_git(repo, "status", "--porcelain")[1]:
            sys.exit("Commit or stash your changes first: the working tree isn't clean.")
    for tool in {OVERNIGHT_BINARIES[h] for h in (args.harness, *args.audit)}:
        if shutil.which(tool) is None:
            sys.exit(f"`{tool}` isn't on PATH.")

    def disk_problem() -> str | None:
        free = shutil.disk_usage(repo).free / 1e9
        return f"only {free:.1f} GB of disk is free (needs {args.min_free_gb:g})" if free < args.min_free_gb else None

    if problem := disk_problem():
        sys.exit(f"Not starting: {problem}.")
    if args.dry_run:
        for pr in todo:
            log(f"PR {pr['number']} — {pr['title']} ({pr['status']})")
        log(f"Then: {'slop-audit with ' + ' and '.join(args.audit) if args.audit else 'stop'}. PRs: {args.harness}, {args.model or 'default model'} ({args.effort}). Check: {args.check or 'none'}")
        return 0

    folder.mkdir(exist_ok=True)
    lock = (folder / "lock").open("w", encoding="utf-8")
    try:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("Another overnight run is active in this repo.")
    env = overnight_env(repo)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")

    def note(line: str) -> None:
        log(line)
        with report.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    def session(name: str, task: str, harness: str) -> str | None:
        """One fresh session. Returns what went wrong, or None."""
        model = args.model if harness == args.harness else None
        cmd = overnight_command(harness, f"{task}\n\n{OVERNIGHT_RULES}", repo, model, args.effort)
        waits_left = args.limit_waits
        while True:
            began = dt.datetime.now()
            code, out = run_with_timeout(cmd, repo, env, args.timeout_minutes)
            log_path = folder / f"{stamp}-{name}-{began:%H%M%S}.log"
            log_path.write_text(out, encoding="utf-8")
            data = overnight_result(out)
            minutes = (dt.datetime.now() - began).total_seconds() / 60
            said = redact_excerpt(str(data.get("result") or out), max_lines=12)
            note(f"\n#### {name}: {began:%H:%M}, {minutes:.0f} min, session {data.get('session_id', '?')}, log {log_path.name}\n\n{said}")
            if code == 0 and not data.get("is_error"):
                return None
            if code is None:
                return f"the session was stopped after {args.timeout_minutes:g} minutes"
            # Only a failed session's text is searched: a good one may be about rate limits.
            if any(m in said.lower() for m in ("usage limit", "rate limit", "limit reached", "hit your limit", "429", "529", "overloaded")) and waits_left > 0:
                waits_left -= 1
                note(f"\nUsage limit or overload. Trying again in {args.limit_wait_minutes:g} minutes.")
                time.sleep(args.limit_wait_minutes * 60)
                continue
            return f"the session failed (exit {code})"

    def stop_reason() -> str | None:
        if blocked.is_file():
            return "it needs your answer:\n\n" + blocked.read_text(encoding="utf-8")
        if stop.is_file():
            stop.unlink()
            return "a STOP file was found"
        return disk_problem()

    def finish(reason: str) -> int:
        note(f"\n**Stopped:** {reason}")
        return 1

    note(f"\n# Overnight run {dt.datetime.now():%Y-%m-%d %H:%M}\n\nPRs: {args.harness}, {args.model or 'default model'} ({args.effort}). Started at `{run_git(repo, 'rev-parse', '--short', 'HEAD')[1]}`.")
    for pr in todo:
        n = pr["number"]
        problem: str | None = None
        for _ in range(OVERNIGHT_SESSIONS_PER_PR):
            if reason := stop_reason():
                return finish(reason)
            task = f"Use the pr-implement skill on PR {n} ({pr['title']}) from .plans/cycle-current.md."
            if problem:
                task += f"\n\nAn earlier session in this run left it unfinished: {problem}\nLook at the PR's block, the branches and `git status`, and finish it."
            failed = session(f"pr-{n}", task, args.harness)
            problem = overnight_pr_problem(repo, n)
            if problem and failed:
                problem = f"{problem}; {failed}"
            if problem is None and args.check:
                # A second try, so a busy machine doesn't cost a repair session.
                for _ in range(2):
                    code, out = run_with_timeout(args.check, repo, env, args.timeout_minutes)
                    if code == 0:
                        break
                (folder / f"{stamp}-pr-{n}-check.log").write_text(out, encoding="utf-8")
                if code != 0:
                    problem = (
                        f"PR {n} is merged, but `{args.check}` fails on dev. Fix the cause on a new branch off dev "
                        f"and merge it. The end of its output:\n{redact_excerpt(out, max_lines=40)}"
                    )
            if problem is None:
                break
            note(f"\nPR {n} isn't finished: {problem}")
        if reason := stop_reason():
            return finish(reason)
        if problem:
            return finish(f"PR {n} wasn't finished in {OVERNIGHT_SESSIONS_PER_PR} sessions: {problem}")
        note(f"\n**PR {n} done**, dev is at `{run_git(repo, 'rev-parse', '--short', 'HEAD')[1]}`.")

    if args.audit:
        audits = repo / ".plans" / "audits"
        seen = lambda: {(p.name, p.stat().st_mtime_ns) for p in audits.glob("*.md")} if audits.is_dir() else set()  # noqa: E731
        scope = f"PRs up to {args.until}" if args.until else "the whole cycle"
        for harness in args.audit:
            before = seen()
            failed = session(
                f"audit-{harness}",
                f"Use the slop-audit skill on the current cycle in .plans/cycle-current.md, covering {scope}. "
                f"Report findings only; don't fix them. Write them to .plans/audits/{dt.date.today()}-cycle-audit-{harness}.md. "
                "Another model may have audited the same range: don't read its file, so the two stay independent.",
                harness,
            )
            if failed or not seen() - before:
                return finish(failed or f"the {harness} audit left no new file in .plans/audits/")
    note("\n**Finished** everything it was asked to do.")
    return 0


def _zsh_quote(text: str | None) -> str:
    """Make help text safe inside a single-quoted _arguments/_describe spec."""
    text = (text or "").replace("[", "(").replace("]", ")").replace(":", "\\:")
    return text.replace("'", "'\\''")


def _zsh_arg_spec(action: argparse.Action) -> str | None:
    if action.help == argparse.SUPPRESS:
        return None
    name = action.dest
    values = f"({' '.join(map(str, action.choices))})" if action.choices else ("_files -/" if name == "dir" else " ")
    if not action.option_strings:
        colon = "::" if action.nargs == "?" else ":"
        return f"'{colon}{name}:{values}'"
    help_text = _zsh_quote(action.help)
    if action.nargs == 0:
        return " ".join(f"'{opt}[{help_text}]'" for opt in action.option_strings)
    return " ".join(f"'{opt}=[{help_text}]:{name}:{values}'" for opt in action.option_strings)


def zsh_completion(parser: argparse.ArgumentParser) -> str:
    """Build a zsh `_wf` completion function from the argparse tree."""
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    helps = {c.dest: c.help for c in sub._choices_actions}
    cmds = " ".join(f"'{name}:{_zsh_quote(helps.get(name))}'" for name in sub.choices)
    cases = []
    for name, sp in sub.choices.items():
        specs = " ".join(filter(None, map(_zsh_arg_spec, sp._actions)))
        cases.append(f"        {name}) _arguments {specs} ;;")
    body = "\n".join(cases)
    return f"""#compdef wf
_wf() {{
  local line state
  _arguments -C '1: :->cmd' '*:: :->args'
  case $state in
    cmd)
      local -a cmds
      cmds=({cmds})
      _describe command cmds ;;
    args)
      case $line[1] in
{body}
      esac ;;
  esac
}}
compdef _wf wf
"""


def cmd_completion(args: argparse.Namespace) -> int:
    print(zsh_completion(build_parser()), end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wf", description="dev-workflow management CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sync = sub.add_parser("sync-global", help="Sync global rules, skills, and hooks to Claude/Codex/Antigravity")
    p_sync.add_argument("--dry-run", action="store_true")
    p_sync.add_argument("--no-hook", action="store_true", help="Leave Claude hooks untouched")
    p_sync.set_defaults(func=cmd_sync_global)

    p_init = sub.add_parser("init", help="Initialize a new project with the unified workflow")
    p_init.add_argument("dir")
    p_init.add_argument("--stack", choices=("python-react", "ts-monorepo", "node", "minimal"), default="minimal")
    p_init.add_argument("--name")
    p_init.add_argument("--dry-run", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_adopt = sub.add_parser("adopt", help="Non-destructively fold an existing repo into dev-workflow")
    p_adopt.add_argument("dir")
    p_adopt.add_argument("--dry-run", action="store_true")
    p_adopt.set_defaults(func=cmd_adopt)

    for setup_parser in (p_init, p_adopt):
        setup_parser.add_argument(
            "--manual-test-target", choices=tuple(MANUAL_TEST_TARGETS.values()),
            help="Set the manual release test target when creating .workflow.toml",
        )

    p_update = sub.add_parser("update", help="Update managed shared scripts in an adopted repo")
    p_update.add_argument("dir")
    p_update.add_argument("--dry-run", action="store_true")
    p_update.add_argument("--force", action="store_true", help="Overwrite scripts that differ from the shared copy")
    p_update.set_defaults(func=cmd_update)

    p_doc = sub.add_parser("doctor", help="Check global harness sync and optional project parity")
    p_doc.add_argument("dir", nargs="?")
    p_doc.set_defaults(func=cmd_doctor)

    p_models = sub.add_parser("models", help="Show recommended models and effort by workload")
    p_models.add_argument("tier", nargs="?", choices=tuple(MODEL_HINTS))
    p_models.add_argument("--hint", help="Resolve a saved model hint to choices for all three harnesses")
    p_models.set_defaults(func=cmd_models)

    p_next = sub.add_parser("next", help="Show saved next step, model hint, and prompt (0 tokens)")
    p_next.add_argument("dir", nargs="?", help="Repo path (defaults to current git repo, or scans ~/code)")
    p_next.add_argument("--all", action="store_true", help="Scan all repos under ~/code (or given dir)")
    p_next.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p_next.set_defaults(func=cmd_next)

    p_brief = sub.add_parser("brief", help="Manage cross-repo end-of-day briefs in ~/code/briefs")
    p_brief.add_argument("--init", action="store_true", help="Create ~/code/briefs/ and state file")
    p_brief.add_argument("--context", action="store_true", help="Print changed-repo digest since last run")
    p_brief.add_argument("--mark-done", action="store_true", help="Record current timestamp and repo SHAs")
    p_brief.add_argument("--run", action="store_true", help="Run bounded brief via Claude or Codex")
    p_brief.add_argument("--dry-run", action="store_true", help="Check idle guard and print command without invoking harness")
    p_brief.add_argument("--harness", choices=("claude", "codex"), default=os.environ.get("WF_BRIEF_HARNESS", "claude"))
    p_brief.add_argument("--max-turns", type=int, default=int(os.environ.get("WF_BRIEF_MAX_TURNS", "40")))
    p_brief.add_argument("--model", default=os.environ.get("WF_BRIEF_MODEL") or None,
                         help="Model override (defaults to WF_BRIEF_MODEL, then opus for Claude or the Codex configuration)")
    p_brief.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"),
                         default=(os.environ.get("WF_BRIEF_EFFORT") or "").strip().lower() or None,
                         help="Reasoning effort override (defaults to WF_BRIEF_EFFORT, then high for Claude or the Codex configuration)")
    p_brief.add_argument("--min-idle-minutes", type=int, default=int(os.environ.get("WF_BRIEF_IDLE_MINUTES", "0")),
                         help="Defer if any changed repo was modified within the last N minutes")
    p_brief.add_argument("--max-idle-days", type=int, default=int(os.environ.get("WF_BRIEF_MAX_IDLE_DAYS", "0")),
                         help="Skip if no changed repo was modified within the last N days")
    p_brief.add_argument("--timeout-minutes", type=int, default=int(os.environ.get("WF_BRIEF_TIMEOUT_MINUTES", "15")),
                         help="Hard timeout for the headless harness run")
    p_brief.set_defaults(func=cmd_brief)

    p_night = sub.add_parser("overnight", help="Run the current cycle's open PRs unattended, one fresh session each")
    p_night.add_argument("dir", nargs="?", help="Repo path (defaults to the current git repo)")
    p_night.add_argument("--until", type=int, help="Last PR number to run (default: all open PRs)")
    p_night.add_argument("--harness", choices=("claude", "codex"), default="claude", help="What implements the PRs")
    p_night.add_argument("--audit", nargs="?", const="other", default="", metavar="HARNESSES",
                         help="Finish with a slop-audit by another provider, or name them: codex,antigravity,claude")
    p_night.add_argument("--check", help="Shell command that must pass on dev after every PR")
    p_night.add_argument("--model", help="Model for the PRs (default: opus for Claude, the configured one for Codex)")
    p_night.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"), default="high")
    p_night.add_argument("--timeout-minutes", type=float, default=180, help="Longest one session or check may take")
    p_night.add_argument("--min-free-gb", type=float, default=3, help="Stop when less disk than this is free")
    p_night.add_argument("--limit-wait-minutes", type=float, default=30, help="Wait this long after a usage limit")
    p_night.add_argument("--limit-waits", type=int, default=12, help="How often one session may wait for a usage limit")
    p_night.add_argument("--dry-run", action="store_true", help="List what would run")
    p_night.set_defaults(func=cmd_overnight)

    p_comp = sub.add_parser("completion", help="Print a shell completion script (zsh)")
    p_comp.add_argument("shell", choices=("zsh",))
    p_comp.set_defaults(func=cmd_completion)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
