#!/usr/bin/env python3
"""Unit tests for Antigravity CLI defaults and deny guardrails in `wf sync-global`."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKFLOW_ROOT / "scripts"))

import wf  # noqa: E402


class TestAntigravityDefaults(unittest.TestCase):
    def test_creates_settings_when_missing_and_respects_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / ".gemini" / "antigravity-cli" / "settings.json"

            dry_msg = wf.sync_antigravity_defaults(cfg, home, dry_run=True)
            self.assertIn("create", dry_msg)
            self.assertFalse(cfg.exists())

            msg = wf.sync_antigravity_defaults(cfg, home, dry_run=False)
            self.assertIn("create", msg)
            self.assertTrue(cfg.is_file())

            data = json.loads(cfg.read_text(encoding="utf-8"))
            self.assertEqual(data["$schema"], wf.ANTIGRAVITY_SETTINGS_SCHEMA)
            self.assertEqual(data["agentMode"], "auto")
            self.assertEqual(data["enableTerminalSandbox"], True)
            self.assertEqual(data["toolPermission"], "proceed-in-sandbox")
            self.assertEqual(data["allowNonWorkspaceAccess"], False)
            self.assertEqual(data["permissions"]["deny"], wf.antigravity_default_deny_rules(home))
            self.assertIn(f"read_file({(home / '.ssh').as_posix()})", data["permissions"]["deny"])

    def test_merges_into_existing_settings_preserving_overrides_and_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / "settings.json"
            cfg.write_text(
                json.dumps(
                    {
                        "colorScheme": "tokyo night",
                        "agentMode": "accept-edits",
                        "permissions": {
                            "allow": ["command(git status)"],
                            "ask": ["command(docker compose)"],
                            "deny": ["command(sudo)", "command(custom-danger)"],
                        },
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            msg = wf.sync_antigravity_defaults(cfg, home, dry_run=False)
            self.assertIn("update", msg)
            self.assertIn("kept agentMode='accept-edits'", msg)

            data = json.loads(cfg.read_text(encoding="utf-8"))
            self.assertEqual(data["colorScheme"], "tokyo night")
            self.assertEqual(data["agentMode"], "accept-edits")
            self.assertEqual(data["enableTerminalSandbox"], True)
            self.assertEqual(data["toolPermission"], "proceed-in-sandbox")
            self.assertEqual(data["allowNonWorkspaceAccess"], False)
            self.assertEqual(data["permissions"]["allow"], ["command(git status)"])
            self.assertEqual(data["permissions"]["ask"], ["command(docker compose)"])
            self.assertIn("command(custom-danger)", data["permissions"]["deny"])
            self.assertEqual(data["permissions"]["deny"].count("command(sudo)"), 1)
            for rule in wf.antigravity_default_deny_rules(home):
                self.assertIn(rule, data["permissions"]["deny"])

            # Second run keeps custom override without rewriting.
            second = wf.sync_antigravity_defaults(cfg, home, dry_run=False)
            self.assertIn("keep", second)

    def test_idempotent_when_defaults_already_set(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / "settings.json"

            wf.sync_antigravity_defaults(cfg, home, dry_run=False)
            before = cfg.read_text(encoding="utf-8")

            second = wf.sync_antigravity_defaults(cfg, home, dry_run=False)
            self.assertIn("ok", second)
            self.assertEqual(cfg.read_text(encoding="utf-8"), before)

    def test_skips_invalid_json_without_overwriting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / "settings.json"
            broken = "{not valid json\n"
            cfg.write_text(broken, encoding="utf-8")

            msg = wf.sync_antigravity_defaults(cfg, home, dry_run=False)
            self.assertIn("skip", msg)
            self.assertEqual(cfg.read_text(encoding="utf-8"), broken)


if __name__ == "__main__":
    unittest.main()
