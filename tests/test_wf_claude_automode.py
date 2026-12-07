#!/usr/bin/env python3
"""Unit tests for Claude Code autoMode checks in `wf doctor`."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
WF_SCRIPT = WORKFLOW_ROOT / "scripts" / "wf.py"
sys.path.insert(0, str(WORKFLOW_ROOT / "scripts"))

import wf  # noqa: E402


class TestClaudeAutoModeDoctor(unittest.TestCase):
    def test_flags_single_repo_global_automode(self) -> None:
        data = {
            "autoMode": {
                "environment": [
                    "**Source control**: The trusted repo (cat-phish/barista-assistant on github.com) and its origin remote only",
                    "**Trusted repo**: /home/agent/code/barista-assistant",
                ]
            }
        }
        warn = wf.check_claude_global_automode(data)
        self.assertIsNotNone(warn)
        self.assertIn("locked to a single repo", warn)

    def test_accepts_generalized_global_automode_with_scoped_soft_deny(self) -> None:
        data = {
            "autoMode": {
                "soft_deny": [
                    "$defaults",
                    "Bash(docker compose exec backend npm run admin -- grant *) in barista-assistant",
                ],
                "environment": [
                    "**Source control**: Personal repositories under /home/agent/code/* and github.com/cat-phish/*",
                    "**Trusted repos**: /home/agent/code/* and their origin remotes under github.com/cat-phish/*",
                ],
            }
        }
        self.assertIsNone(wf.check_claude_global_automode(data))

    def test_project_doctor_warns_on_inert_repo_automode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "demo"
            (repo / ".claude").mkdir(parents=True)
            (repo / ".claude" / "settings.local.json").write_text(
                json.dumps({"autoMode": {"environment": ["foo"]}}) + "\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, str(WF_SCRIPT), "doctor", str(repo)],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn(".claude/settings.local.json contains 'autoMode'", proc.stdout)
            self.assertIn("Claude Code ignores in project files", proc.stdout)


if __name__ == "__main__":
    unittest.main()
