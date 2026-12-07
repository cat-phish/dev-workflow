#!/usr/bin/env python3
"""Unit tests for Codex approval default syncing in `wf sync-global`."""

from __future__ import annotations

import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKFLOW_ROOT / "scripts"))

import wf  # noqa: E402


class TestCodexApprovalDefaults(unittest.TestCase):
    def test_creates_config_when_missing_and_respects_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / ".codex" / "config.toml"

            dry_msg = wf.sync_codex_approval_defaults(cfg, dry_run=True)
            self.assertIn("create", dry_msg)
            self.assertFalse(cfg.exists())

            msg = wf.sync_codex_approval_defaults(cfg, dry_run=False)
            self.assertIn("create", msg)
            self.assertTrue(cfg.is_file())
            data = tomllib.loads(cfg.read_text(encoding="utf-8"))
            self.assertEqual(data["approval_policy"], "on-request")
            self.assertEqual(data["approvals_reviewer"], "auto_review")

    def test_inserts_at_root_before_first_table_and_preserves_sections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.toml"
            cfg.write_text(
                'model = "gpt-6.2-sol"\n'
                'model_reasoning_effort = "medium"\n'
                "\n"
                "[tui]\n"
                "status_line_use_colors = true\n"
                '\n[projects."/tmp/demo"]\n'
                'trust_level = "trusted"\n',
                encoding="utf-8",
            )

            msg = wf.sync_codex_approval_defaults(cfg, dry_run=False)
            self.assertIn("update", msg)

            text = cfg.read_text(encoding="utf-8")
            self.assertLess(text.index("approval_policy"), text.index("[tui]"))
            self.assertLess(text.index("approvals_reviewer"), text.index("[tui]"))

            data = tomllib.loads(text)
            self.assertEqual(data["model"], "gpt-6.2-sol")
            self.assertEqual(data["approval_policy"], "on-request")
            self.assertEqual(data["approvals_reviewer"], "auto_review")
            self.assertEqual(data["tui"]["status_line_use_colors"], True)
            self.assertEqual(data["projects"]["/tmp/demo"]["trust_level"], "trusted")

            # Second run is idempotent.
            second = wf.sync_codex_approval_defaults(cfg, dry_run=False)
            self.assertIn("ok", second)
            self.assertEqual(cfg.read_text(encoding="utf-8"), text)

    def test_inserts_only_missing_key_and_preserves_custom_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.toml"
            cfg.write_text(
                'approval_policy = "never"\n'
                "[tui]\n"
                "status_line_use_colors = true\n",
                encoding="utf-8",
            )

            msg = wf.sync_codex_approval_defaults(cfg, dry_run=False)
            self.assertIn("update", msg)
            self.assertIn("kept", msg)

            data = tomllib.loads(cfg.read_text(encoding="utf-8"))
            self.assertEqual(data["approval_policy"], "never")
            self.assertEqual(data["approvals_reviewer"], "auto_review")

            # Subsequent run keeps the custom override without editing.
            second = wf.sync_codex_approval_defaults(cfg, dry_run=False)
            self.assertIn("keep", second)

    def test_appends_when_file_has_no_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.toml"
            cfg.write_text('model = "gpt-6.2-sol"', encoding="utf-8")

            msg = wf.sync_codex_approval_defaults(cfg, dry_run=False)
            self.assertIn("update", msg)
            data = tomllib.loads(cfg.read_text(encoding="utf-8"))
            self.assertEqual(data["model"], "gpt-6.2-sol")
            self.assertEqual(data["approval_policy"], "on-request")
            self.assertEqual(data["approvals_reviewer"], "auto_review")

    def test_skips_invalid_toml_without_overwriting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.toml"
            broken = 'model = "unterminated\n'
            cfg.write_text(broken, encoding="utf-8")

            msg = wf.sync_codex_approval_defaults(cfg, dry_run=False)
            self.assertIn("skip", msg)
            self.assertEqual(cfg.read_text(encoding="utf-8"), broken)


if __name__ == "__main__":
    unittest.main()
