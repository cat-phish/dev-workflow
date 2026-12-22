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
        "model": "opus",
        "effort": "high",
        "min_idle_minutes": 0,
        "max_idle_days": 0,
        "timeout_minutes": 15,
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

    def test_skips_run_after_max_idle_days_without_advancing_state_and_resumes_on_activity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = init_temp_repo(root, "demo")
            briefs = root / "briefs"
            state_path = briefs / ".state.json"
            target = briefs / "docs" / "2026" / "12-December" / "W50" / "2026-12-12.md"
            initial_sha = wf.run_git(repo, "rev-parse", "HEAD")[1]
            briefs.mkdir(parents=True, exist_ok=True)
            state_path.write_text(
                '{\n  "last_run": "2026-12-01T12:00:00Z",\n  "repos": {\n    "demo": {"last_branch": "dev", "last_sha": "'
                + initial_sha
                + '"}\n  }\n}\n',
                encoding="utf-8",
            )
            before_state = state_path.read_text(encoding="utf-8")

            stale_date = "2026-12-05T12:00:00Z"
            (repo / "app.txt").write_text("stale unbriefed work\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(
                ["git", "-C", str(repo), "commit", "-m", "stale work"],
                check=True,
                capture_output=True,
                env={**wf.os.environ, "GIT_AUTHOR_DATE": stale_date, "GIT_COMMITTER_DATE": stale_date},
            )

            now_ts = 1797120000.0  # 2026-12-13T00:00:00Z (>7 days after stale_date)
            real_run = subprocess.run
            harness_calls: list[list[str]] = []

            def spy_run(cmd: list[str], *args: object, **kwargs: object) -> object:
                if cmd and cmd[0] in ("claude", "codex"):
                    harness_calls.append(cmd)
                    return subprocess.CompletedProcess(cmd, 0)
                return real_run(cmd, *args, **kwargs)

            buf = io.StringIO()
            with (
                mock.patch.object(sys, "argv", ["wf", "brief", "--run"]),
                mock.patch.dict(wf.os.environ, {"WF_BRIEF_MAX_IDLE_DAYS": "3"}),
                mock.patch.object(wf, "CODE_ROOT", root),
                mock.patch.object(wf, "BRIEFS_ROOT", briefs),
                mock.patch.object(wf, "BRIEFS_STATE", state_path),
                mock.patch.object(wf, "brief_target_path", return_value=target),
                mock.patch.object(wf.tempfile, "gettempdir", return_value=tmp),
                mock.patch.object(wf.time, "time", return_value=now_ts),
                mock.patch.object(wf.subprocess, "run", side_effect=spy_run),
                redirect_stdout(buf),
            ):
                self.assertEqual(wf.main(), 0)
            self.assertEqual(harness_calls, [])
            self.assertIn("max-idle guard", buf.getvalue())
            self.assertIn("0 tokens spent", buf.getvalue())
            self.assertFalse(target.exists())
            self.assertEqual(state_path.read_text(encoding="utf-8"), before_state)

            # Touching a file makes activity fresh again; run resumes and includes pending work.
            (repo / "app.txt").write_text("fresh edit\n", encoding="utf-8")
            wf.os.utime(repo / "app.txt", (now_ts - 3600, now_ts - 3600))
            buf_resume = io.StringIO()
            with (
                mock.patch.object(sys, "argv", ["wf", "brief", "--run", "--dry-run"]),
                mock.patch.dict(wf.os.environ, {"WF_BRIEF_MAX_IDLE_DAYS": "3"}),
                mock.patch.object(wf, "CODE_ROOT", root),
                mock.patch.object(wf, "BRIEFS_ROOT", briefs),
                mock.patch.object(wf, "BRIEFS_STATE", state_path),
                mock.patch.object(wf, "brief_target_path", return_value=target),
                mock.patch.object(wf.tempfile, "gettempdir", return_value=tmp),
                mock.patch.object(wf.time, "time", return_value=now_ts),
                mock.patch.object(wf.subprocess, "run", side_effect=spy_run),
                redirect_stdout(buf_resume),
            ):
                self.assertEqual(wf.main(), 0)
            self.assertIn("[DRY RUN] Would run", buf_resume.getvalue())
            self.assertIn("demo", buf_resume.getvalue())

        service = (WORKFLOW_ROOT / "deploy" / "wf-daily-brief.service").read_text(encoding="utf-8")
        self.assertIn("Environment=WF_BRIEF_MAX_IDLE_DAYS=3", service)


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
            ("claude", "", "", [], "opus", "high", "opus (high)"),
            ("claude", "sonnet", "medium", [], "sonnet", "medium", "sonnet (medium)"),
            ("claude", "sonnet", "low", ["--model", "haiku", "--effort", "medium"], "haiku", "medium", "haiku (medium)"),
            ("codex", "", "", [], None, None, "Codex configured default"),
            ("codex", "gpt-6.3-astra", "high", [], "gpt-6.3-astra", "high", "gpt-6.3-astra (high)"),
            ("codex", "gpt-6-luna", "low", ["--model", "gpt-6.2-sol", "--effort", "medium"], "gpt-6.2-sol", "medium", "gpt-6.2-sol (medium)"),
        )
        for harness, env_model, env_effort, options, expected_model, expected_effort, reported_model in cases:
            with self.subTest(harness=harness, env_model=env_model, env_effort=env_effort, options=options):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    target = root / "brief.md"
                    argv = ["wf", "brief", "--run", "--harness", harness, *options]
                    buf = io.StringIO()
                    with (
                        mock.patch.object(sys, "argv", argv),
                        mock.patch.dict(wf.os.environ, {"WF_BRIEF_MODEL": env_model, "WF_BRIEF_EFFORT": env_effort}),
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
                        self.assertIn(f"Model: {reported_model}\n", buf.getvalue())
                        self.assertIn("Timeout: 15m\n", buf.getvalue())

                        argv.pop()
                        self.assertEqual(wf.main(), 1)
                        command = run.call_args.args[0]
                        self.assertEqual(run.call_args.kwargs["timeout"], 15 * 60)
                        if expected_model is None:
                            self.assertNotIn("--model", command)
                        else:
                            self.assertEqual(command[command.index("--model") + 1], expected_model)
                        if harness == "claude":
                            self.assertEqual(command[command.index("--effort") + 1], expected_effort)
                            prompt = command[command.index("-p") + 1]
                        else:
                            if expected_effort is None:
                                self.assertNotIn("-c", command)
                            else:
                                self.assertEqual(command[command.index("-c") + 1], f"model_reasoning_effort={expected_effort}")
                            prompt = command[-1]
                        self.assertIn(f"- **Model:** {harness} / {reported_model}", prompt)
                        self.assertIn("lightweight read-only audit", prompt)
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
                self.assertEqual(command[command.index("--max-turns") + 1], "40")
                prompt = command[command.index("-p") + 1]
                self.assertIn("open-findings.md", prompt)
                self.assertIn("Batch read-only checks", prompt)

    def test_max_turns_after_mark_done_counts_as_success(self) -> None:
        # The harness can hit --max-turns on its closing reply after the brief is
        # written and `wf brief --mark-done` already ran (2026-12-22 run).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "brief.md"
            state = {"last_run": "2026-12-21T12:04:00Z"}

            def finished_then_hit_max_turns(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess:
                target.write_text("# Daily Brief\n", encoding="utf-8")
                state["last_run"] = "2026-12-22T12:02:04Z"
                return subprocess.CompletedProcess([], 1, stdout="Error: Reached max turns (25)\n", stderr="")

            argv = ["wf", "brief", "--run", "--harness", "claude"]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(wf, "CODE_ROOT", root),
                mock.patch.object(wf, "init_briefs_dir"),
                mock.patch.object(wf, "load_brief_state", side_effect=lambda: dict(state)),
                mock.patch.object(wf, "discover_changed_repos", return_value=[{"name": "demo", "branch": "dev"}]),
                mock.patch.object(wf, "brief_target_path", return_value=target),
                mock.patch.object(wf.tempfile, "gettempdir", return_value=tmp),
                mock.patch.object(wf.subprocess, "run", side_effect=finished_then_hit_max_turns),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(wf.main(), 0)
            self.assertEqual(target.read_text(encoding="utf-8"), "# Daily Brief\n")

    def test_max_turns_before_mark_done_still_records_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "brief.md"

            def wrote_brief_only(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess:
                target.write_text("# Daily Brief\n", encoding="utf-8")
                return subprocess.CompletedProcess([], 1, stdout="Error: Reached max turns (40)\n", stderr="")

            argv = ["wf", "brief", "--run", "--harness", "claude"]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(wf, "CODE_ROOT", root),
                mock.patch.object(wf, "init_briefs_dir"),
                mock.patch.object(wf, "load_brief_state", return_value={"last_run": "2026-12-21T12:04:00Z"}),
                mock.patch.object(wf, "discover_changed_repos", return_value=[{"name": "demo", "branch": "dev"}]),
                mock.patch.object(wf, "brief_target_path", return_value=target),
                mock.patch.object(wf.tempfile, "gettempdir", return_value=tmp),
                mock.patch.object(wf.subprocess, "run", side_effect=wrote_brief_only),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(wf.main(), 1)
            self.assertIn("## Run Error", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
