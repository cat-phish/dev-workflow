#!/usr/bin/env python3
"""Unit tests for Claude Code autoMode checks in `wf doctor`."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
WF_SCRIPT = WORKFLOW_ROOT / "scripts" / "wf.py"
sys.path.insert(0, str(WORKFLOW_ROOT / "scripts"))

import wf  # noqa: E402


class TestClaudeAutoModeDoctor(unittest.TestCase):
    def test_retired_context_hook_stays_quiet_for_an_existing_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "session.jsonl"
            transcript.write_bytes(b" " * (418 * 1024))
            result = subprocess.run(
                [sys.executable, str(WORKFLOW_ROOT / "hooks" / "wf-context-nudge.py")],
                input=json.dumps({"session_id": "existing-session", "transcript_path": str(transcript)}),
                env={"TMPDIR": tmp},
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(result.stdout, "")
            self.assertEqual(list(Path(tmp).iterdir()), [transcript])

    def test_sync_removes_only_the_workflow_context_hook(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            settings = home / ".claude" / "settings.json"
            settings.parent.mkdir()
            hook_path = settings.parent / "hooks" / "wf-context-nudge.py"
            retired = {"type": "command", "command": f"python3 {hook_path}"}
            custom = {"type": "command", "command": "notify-done"}
            data = {
                "hooks": {
                    "Stop": [{"hooks": [retired]}, {"matcher": "", "hooks": [custom, retired]}],
                    "PreToolUse": [{"hooks": [custom]}],
                },
                "autoMode": {"environment": ["Project files"]},
            }
            original = json.dumps(data)
            settings.write_text(original, encoding="utf-8")
            with patch.object(wf, "HOME", home):
                wf.remove_claude_context_nudge(hook_path, dry_run=True)
                self.assertEqual(settings.read_text(encoding="utf-8"), original)
                wf.remove_claude_context_nudge(hook_path, dry_run=False)
                data["hooks"]["Stop"] = [{"matcher": "", "hooks": [custom]}]
                self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), data)
                cleaned = json.dumps(data)
                settings.write_text(cleaned, encoding="utf-8")
                wf.remove_claude_context_nudge(hook_path, dry_run=False)
                self.assertEqual(settings.read_text(encoding="utf-8"), cleaned)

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
