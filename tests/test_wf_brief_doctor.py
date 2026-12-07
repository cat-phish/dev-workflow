#!/usr/bin/env python3
"""Unit tests for warn-only global `wf doctor` injection in `wf brief --context`."""

from __future__ import annotations

import argparse
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKFLOW_ROOT / "scripts"))

import wf  # noqa: E402


def init_temp_repo(root: Path, name: str) -> Path:
    repo = root / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", "dev"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
    (repo / "app.txt").write_text("hello\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)
    return repo


def make_brief_args(**overrides: object) -> argparse.Namespace:
    base = {
        "init": False,
        "context": True,
        "mark_done": False,
        "run": False,
        "dry_run": False,
        "harness": "claude",
        "max_turns": 12,
        "model": "sonnet",
        "min_idle_minutes": 0,
        "timeout_minutes": 10,
    }
    base.update(overrides)
    return argparse.Namespace(**base)


class TestBriefDoctorHook(unittest.TestCase):
    def test_context_omits_doctor_section_when_global_doctor_is_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_temp_repo(root, "demo")
            briefs = root / "briefs"
            buf = io.StringIO()
            with (
                mock.patch.object(wf, "CODE_ROOT", root),
                mock.patch.object(wf, "BRIEFS_ROOT", briefs),
                mock.patch.object(wf, "BRIEFS_STATE", briefs / ".state.json"),
                mock.patch.object(wf, "collect_global_doctor_results", return_value=[("OK", "all good")]),
                redirect_stdout(buf),
            ):
                rc = wf.cmd_brief(make_brief_args())
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("## demo", out)
            self.assertNotIn("Global wf doctor warnings", out)

    def test_context_appends_only_warn_lines_when_global_drift_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_temp_repo(root, "demo")
            briefs = root / "briefs"
            buf = io.StringIO()
            fake_results = [
                ("OK", "Claude rules: linked"),
                ("WARN", "Antigravity ponytail bridge: missing/stale ponytail (run: wf sync-global)"),
                ("WARN", "Codex approval defaults missing"),
            ]
            with (
                mock.patch.object(wf, "CODE_ROOT", root),
                mock.patch.object(wf, "BRIEFS_ROOT", briefs),
                mock.patch.object(wf, "BRIEFS_STATE", briefs / ".state.json"),
                mock.patch.object(wf, "collect_global_doctor_results", return_value=fake_results),
                redirect_stdout(buf),
            ):
                rc = wf.cmd_brief(make_brief_args())
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("## Global wf doctor warnings (2)", out)
            self.assertIn("Antigravity ponytail bridge", out)
            self.assertIn("Codex approval defaults missing", out)
            self.assertNotIn("Claude rules: linked", out)

    def test_context_still_returns_no_changes_when_idle_even_with_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            briefs = root / "briefs"
            buf = io.StringIO()
            with (
                mock.patch.object(wf, "CODE_ROOT", root),
                mock.patch.object(wf, "BRIEFS_ROOT", briefs),
                mock.patch.object(wf, "BRIEFS_STATE", briefs / ".state.json"),
                mock.patch.object(wf, "collect_global_doctor_results", return_value=[("WARN", "some drift")]),
                redirect_stdout(buf),
            ):
                rc = wf.cmd_brief(make_brief_args())
            self.assertEqual(rc, 0)
            self.assertEqual(buf.getvalue().strip(), "NO_CHANGES")


if __name__ == "__main__":
    unittest.main()
