#!/usr/bin/env python3
"""Unit tests for daily brief context and harness selection."""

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
    (repo / ".workflow.toml").write_text("version = 1\n", encoding="utf-8")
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


def setUpModule() -> None:
    # Any existing file counts as the "briefs enabled" marker.
    patcher = mock.patch.object(wf, "BRIEF_MARKER", Path(__file__))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


class TestBriefGates(unittest.TestCase):
    def test_does_nothing_without_marker_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            buf = io.StringIO()
            with (
                mock.patch.object(wf, "BRIEF_MARKER", root / "missing"),
                mock.patch.object(wf, "BRIEFS_ROOT", root / "briefs"),
                mock.patch.object(wf.subprocess, "run") as run,
                redirect_stdout(buf),
            ):
                self.assertEqual(wf.cmd_brief(make_brief_args(context=False, run=True)), 0)
            run.assert_not_called()
            self.assertIn("BRIEF_DISABLED", buf.getvalue())
            self.assertFalse((root / "briefs").exists())

    def test_skips_repos_without_workflow_toml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_temp_repo(root, "opted-in")
            (init_temp_repo(root, "opted-out") / ".workflow.toml").unlink()
            with mock.patch.object(wf, "CODE_ROOT", root):
                names = [r["name"] for r in wf.discover_changed_repos({})]
            self.assertEqual(names, ["opted-in"])

    def test_skips_triage_commits_but_keeps_other_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = [
                ("old-triage", "docs: add backlog items from morning plan", "BACKLOG.md", False),
                ("new-triage", "docs: add backlog items from brief plan", "BACKLOG.md", False),
                ("manual", "docs: review overdue backlog", "BACKLOG.md", False),
                ("mixed", "docs: add backlog items from brief plan", "BACKLOG.md", True),
                ("custom-triage", "docs: add backlog items from brief plan", "tasks.md", False),
            ]
            state = {"repos": {}}
            for name, subject, backlog, changes_code in cases:
                repo = init_temp_repo(root, name)
                if backlog != "BACKLOG.md":
                    (repo / ".workflow.toml").write_text(f'[specs]\nbacklog = "{backlog}"\n', encoding="utf-8")
                    subprocess.run(["git", "-C", str(repo), "commit", "-am", "configure backlog"], check=True, capture_output=True)
                state["repos"][name] = {"last_sha": wf.run_git(repo, "rev-parse", "HEAD")[1]}
                (repo / backlog).write_text("- Follow-up\n", encoding="utf-8")
                if changes_code:
                    (repo / "app.txt").write_text("changed\n", encoding="utf-8")
                subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
                subprocess.run(["git", "-C", str(repo), "commit", "-m", subject], check=True, capture_output=True)

            with mock.patch.object(wf, "CODE_ROOT", root):
                self.assertEqual([r["name"] for r in wf.discover_changed_repos(state)], ["manual", "mixed"])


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
            self.assertIn(f"Open findings path: {briefs / 'docs' / 'open-findings.md'}", out)
            self.assertTrue((briefs / "docs" / "open-findings.md").is_file())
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


class TestBriefModel(unittest.TestCase):
    def test_selects_and_reports_model_for_each_harness(self) -> None:
        cases = (
            ("claude", "", [], "sonnet"),
            ("claude", "sonnet", ["--model", "haiku"], "haiku"),
            ("codex", "", [], None),
            ("codex", "gpt-6-luna", [], "gpt-6-luna"),
            ("codex", "gpt-6-luna", ["--model", "gpt-6.2-sol"], "gpt-6.2-sol"),
        )
        for harness, env_model, options, expected_model in cases:
            with self.subTest(harness=harness, env_model=env_model, options=options):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    target = root / "brief.md"
                    argv = ["wf", "brief", "--run", "--harness", harness, *options]
                    buf = io.StringIO()
                    with (
                        mock.patch.object(sys, "argv", argv),
                        mock.patch.dict(wf.os.environ, {"WF_BRIEF_MODEL": env_model}),
                        mock.patch.object(wf, "CODE_ROOT", root),
                        mock.patch.object(wf, "init_briefs_dir"),
                        mock.patch.object(wf, "load_brief_state", return_value={}),
                        mock.patch.object(wf, "discover_changed_repos", return_value=[{"name": "demo", "branch": "dev"}]),
                        mock.patch.object(wf, "brief_target_path", return_value=target),
                        mock.patch.object(wf.tempfile, "gettempdir", return_value=tmp),
                        mock.patch.object(wf.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as run,
                        redirect_stdout(buf),
                    ):
                        argv.append("--dry-run")
                        self.assertEqual(wf.main(), 0)
                        run.assert_not_called()
                        reported_model = expected_model or "Codex configured default"
                        self.assertIn(f"Model: {reported_model}\n", buf.getvalue())

                        argv.pop()
                        self.assertEqual(wf.main(), 1)
                        command = run.call_args.args[0]
                        if expected_model is None:
                            self.assertNotIn("--model", command)
                        else:
                            self.assertEqual(command[command.index("--model") + 1], expected_model)
                        self.assertIn(f"(`{reported_model}`)", target.read_text(encoding="utf-8"))

    def test_claude_run_allows_read_only_git_diff_inspection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "brief.md"
            argv = ["wf", "brief", "--run", "--harness", "claude"]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(wf, "CODE_ROOT", root),
                mock.patch.object(wf, "init_briefs_dir"),
                mock.patch.object(wf, "load_brief_state", return_value={}),
                mock.patch.object(wf, "discover_changed_repos", return_value=[{"name": "demo", "branch": "dev"}]),
                mock.patch.object(wf, "brief_target_path", return_value=target),
                mock.patch.object(wf.tempfile, "gettempdir", return_value=tmp),
                mock.patch.object(wf.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as run,
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(wf.main(), 1)
                command = run.call_args.args[0]
                allowed = command[command.index("--allowedTools") + 1].split(",")
                docs = f"/{wf.BRIEFS_ROOT / 'docs'}/**"
                for expected in (
                    "Bash(wf brief *)",
                    "Bash(git -C demo diff)",
                    "Bash(git -C demo diff *)",
                    "Bash(git -C demo show *)",
                    "Bash(git -C demo log *)",
                    "Bash(git -C demo status *)",
                    f"Bash(git -C {root / 'demo'} diff *)",
                    f"Edit({docs})",
                ):
                    self.assertIn(expected, allowed)
                # A * before the subcommand would let `-c` / `--exec-path` through.
                self.assertFalse(any(entry.startswith("Bash(git -C *") for entry in allowed))
                self.assertNotIn("Edit", allowed)
                self.assertFalse(any(entry.startswith("Write") for entry in allowed))
                for forbidden in ("commit", "checkout", "push", "reset", "add", "clean"):
                    self.assertFalse(any(forbidden in entry for entry in allowed))
                self.assertEqual(command[command.index("--max-turns") + 1], "25")
                self.assertIn("open-findings.md", command[command.index("-p") + 1])


if __name__ == "__main__":
    unittest.main()
