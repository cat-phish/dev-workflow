#!/usr/bin/env python3
"""Unit tests for `wf next` bookmark parsing, fallback inference, and multi-repo scanning."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
WF_SCRIPT = WORKFLOW_ROOT / "scripts" / "wf.py"
sys.path.insert(0, str(WORKFLOW_ROOT / "scripts"))

import wf  # noqa: E402


def init_temp_repo(root: Path, name: str, branch: str = "dev") -> Path:
    repo = root / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", branch], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
    (repo / ".gitignore").write_text(".plans/\n", encoding="utf-8")
    (repo / "app.txt").write_text("hello\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)
    return repo


class TestWfNext(unittest.TestCase):
    def test_parses_next_md_bookmark(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp), "demo")
            plans = repo / ".plans"
            plans.mkdir()
            (plans / "next.md").write_text(
                "# Next Step\n\n"
                "- **Updated:** 2026-12-06 20:45\n"
                "- **Branch:** dev (at `abc1234`)\n"
                "- **Last completed:** Drafted F-EXPORT spec\n"
                "- **Next skill:** cycle-plan\n"
                "- **Model:** Sonnet (High) (alt: Gemini Neon Medium/High)\n"
                "- **Plan mode:** No\n"
                "- **Prompt:** Use the cycle-plan skill for approved spec F-EXPORT.\n"
                "- **Read first:** docs/specs/features/F-EXPORT.md\n"
                "- **Waiting on:** human review and approval of docs/specs/features/F-EXPORT.md\n",
                encoding="utf-8",
            )

            info = wf.inspect_repo_next(repo)
            self.assertEqual(info["status"], "active")
            self.assertEqual(info["source"], ".plans/next.md")
            self.assertEqual(info["next_skill"], "cycle-plan")
            self.assertEqual(info["model"], "Sonnet (High) (alt: Gemini Neon Medium/High)")
            self.assertIn(
                f"Options: {self.model_hint('standard')}",
                wf.format_repo_next(info),
            )
            self.assertIn(
                "Prompt:  Use the cycle-plan skill for approved spec F-EXPORT. "
                "Expected: Sonnet (High) (alt: Gemini Neon Medium/High) | Plan mode: No",
                wf.format_repo_next(info),
            )
            self.assertEqual(info["plan_mode"], "No")
            self.assertEqual(info["read_first"], "docs/specs/features/F-EXPORT.md")
            self.assertIn("human review", info["waiting_on"])
            self.assertEqual(info["warnings"], [])

    def test_plan_mode_yes_prefixes_prompt_with_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp), "demo")
            (repo / ".plans").mkdir()
            (repo / ".plans" / "next.md").write_text(
                "# Next Step\n\n"
                "- **Next skill:** pr-implement\n"
                "- **Model:** Sonnet (High)\n"
                "- **Plan mode:** Yes\n"
                "- **Prompt:** Use the pr-implement skill on PR 2.\n",
                encoding="utf-8",
            )
            self.assertIn(
                "Prompt:  /plan Use the pr-implement skill on PR 2. Expected: Sonnet (High) | Plan mode: Yes",
                wf.format_repo_next(wf.inspect_repo_next(repo)),
            )

    def test_detects_stale_pr_bookmark_against_cycle_current(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp), "demo")
            plans = repo / ".plans"
            plans.mkdir()
            (plans / "cycle-current.md").write_text(
                "# Cycle\n\n"
                "### PR 2 — Add export endpoint\n"
                "- **Status:** done\n"
                "- **Model hint & /plan:** Sonnet (High) | No\n\n"
                "### PR 3 — Add export button\n"
                "- **Status:** todo\n"
                "- **Model hint & /plan:** Sonnet (High) | No\n",
                encoding="utf-8",
            )
            (plans / "next.md").write_text(
                "# Next Step\n\n"
                "- **Next skill:** pr-implement\n"
                "- **Model:** Sonnet (High)\n"
                "- **Plan mode:** No\n"
                "- **Prompt:** Use the pr-implement skill on PR 2 (Add export endpoint) from .plans/cycle-current.md.\n"
                "- **Waiting on:** none\n",
                encoding="utf-8",
            )

            info = wf.inspect_repo_next(repo)
            self.assertEqual(info["source"], ".plans/next.md")
            self.assertEqual(info["waiting_on"], "")
            self.assertEqual(len(info["warnings"]), 1)
            self.assertIn("PR 2", info["warnings"][0])
            self.assertIn("done", info["warnings"][0])

    def test_fallback_to_handoff_md(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp), "demo")
            plans = repo / ".plans"
            plans.mkdir()
            (plans / "handoff.md").write_text(
                "# Handoff\n\n"
                "- **Date & Branch:** 2026-12-06, feat/auth\n"
                "- **Goal:** Finish token refresh tests\n"
                "- **Recommended next chat:** Opus (High) (alt: Gemini Carbon High) | /plan: Yes\n",
                encoding="utf-8",
            )

            info = wf.inspect_repo_next(repo)
            self.assertEqual(info["status"], "active")
            self.assertEqual(info["source"], ".plans/handoff.md")
            self.assertEqual(info["model"], "Opus (High) (alt: Gemini Carbon High)")
            self.assertIn(
                f"Options: {self.model_hint('deep')}",
                wf.format_repo_next(info),
            )
            self.assertEqual(info["plan_mode"], "Yes")
            self.assertIn(".plans/handoff.md", info["prompt"])

    def test_fallback_to_cycle_current_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp), "demo")
            plans = repo / ".plans"
            plans.mkdir()
            cycle = plans / "cycle-current.md"

            # Paused PR takes priority over todo PR.
            cycle.write_text(
                "### PR 1 — First\n"
                "- **Status:** done\n"
                "- **Model hint & /plan:** Sonnet (High) | No\n\n"
                "### PR 2 — Second\n"
                "- **Status:** todo\n"
                "- **Model hint & /plan:** Sonnet (High) | No\n\n"
                "### PR 3 — Third\n"
                "- **Status:** paused\n"
                "- **Model hint & /plan:** Opus (High) | Yes\n",
                encoding="utf-8",
            )
            info = wf.inspect_repo_next(repo)
            self.assertEqual(info["source"], ".plans/cycle-current.md")
            self.assertEqual(info["next_skill"], "pr-implement")
            self.assertIn("PR 3 (Third)", info["prompt"])
            self.assertEqual(info["plan_mode"], "Yes")

            # First todo PR when none paused/in-progress.
            cycle.write_text(
                "### PR 1 — First\n"
                "- **Status:** done\n"
                "- **Model hint & /plan:** Sonnet (High) | No\n\n"
                "### PR 2 — Second\n"
                "- **Status:** todo\n"
                "- **Model hint & /plan:** Sonnet (High) | No\n",
                encoding="utf-8",
            )
            info = wf.inspect_repo_next(repo)
            self.assertIn("PR 2 (Second)", info["prompt"])
            self.assertEqual(info["plan_mode"], "No")

            # All PRs done, no audit -> slop-audit.
            cycle.write_text(
                "### PR 1 — First\n"
                "- **Status:** done\n"
                "- **Model hint & /plan:** Sonnet (High) | No\n",
                encoding="utf-8",
            )
            info = wf.inspect_repo_next(repo)
            self.assertEqual(info["next_skill"], "slop-audit")
            self.assertEqual(info["model"], self.model_hint("deep"))

            # Audit exists -> retro.
            audits = plans / "audits"
            audits.mkdir()
            (audits / "2026-12-06-cycle-audit.md").write_text("# Audit\n", encoding="utf-8")
            info = wf.inspect_repo_next(repo)
            self.assertEqual(info["next_skill"], "retro")
            self.assertEqual(info["model"], self.model_hint("standard"))

    def model_hint(self, *args: str) -> str:
        return subprocess.check_output(
            [sys.executable, str(WF_SCRIPT), "models", *args],
            text=True,
        ).strip()

    def test_legacy_pr_hint_resolves_to_same_choices_for_handoffs(self) -> None:
        legacy = "GPT / Codex (Medium) (alt: Gemini Hydrogen)"
        choices = self.model_hint("--hint", legacy)
        self.assertEqual(choices, self.model_hint("light"))
        self.assertEqual(self.model_hint("standard", "--hint", f"{legacy} | No"), choices)
        self.assertEqual(self.model_hint("deep", "--hint", ""), self.model_hint("deep"))
        self.assertEqual(self.model_hint("--hint", choices), choices)
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp), "demo")
            plans = repo / ".plans"
            plans.mkdir()
            (plans / "cycle-current.md").write_text(
                f"### PR 5 — Verify pin order across restarts\n"
                f"- **Status:** todo\n- **Model hint & /plan:** {legacy} | No\n",
                encoding="utf-8",
            )
            info = wf.inspect_repo_next(repo)
            self.assertEqual(info["model"], legacy)
            self.assertEqual(info["plan_mode"], "No")
            self.assertIn(f"Options: {choices}", wf.format_repo_next(info))

    def test_three_harness_hint_round_trips_in_text_and_json(self) -> None:
        self.assertEqual(
            self.model_hint("light"),
            "Claude Code: Sonnet 5.5 (Low), Codex: GPT-6.2 Sol (Low), Antigravity: Gemini 4 Hydrogen (Medium)",
        )
        hint = self.model_hint("standard")
        self.assertEqual(
            hint,
            "Claude Code: Opus 5.5 (Medium), Codex: GPT-6.3 Astra (Medium), Antigravity: Gemini 4 Neon (High)",
        )
        self.assertEqual(
            self.model_hint("deep"),
            "Claude Code: Opus 5.5 (High), Codex: GPT-6.3 Astra (High), Antigravity: Gemini 4 Carbon (High)",
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp), "demo")
            plans = repo / ".plans"
            plans.mkdir()
            (plans / "cycle-current.md").write_text(
                f"### PR 1 — First\n- **Status:** todo\n- **Model hint & /plan:** {hint} | No\n",
                encoding="utf-8",
            )
            command = [sys.executable, str(WORKFLOW_ROOT / "scripts" / "wf.py"), "next", str(repo)]
            output = subprocess.check_output(command, text=True)
            self.assertIn(f"{hint} | /plan: No", output)
            self.assertNotIn("Options:", output)
            info = json.loads(subprocess.check_output([*command, "--json"], text=True))
            self.assertEqual(info["model"], hint)
            self.assertEqual(info["plan_mode"], "No")

    def test_idle_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp), "clean-repo")
            info = wf.inspect_repo_next(repo)
            self.assertEqual(info["status"], "idle")
            self.assertEqual(info["source"], "none")
            self.assertIn("no saved next step", wf.format_repo_next(info))

    def test_cli_all_and_json_ordering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            idle_repo = init_temp_repo(root, "alpha-idle")
            older_repo = init_temp_repo(root, "beta-older")
            newer_repo = init_temp_repo(root, "gamma-newer")

            (older_repo / ".plans").mkdir()
            older_next = older_repo / ".plans" / "next.md"
            older_next.write_text(
                "- **Next skill:** retro\n"
                "- **Model:** Sonnet 5.5 (High)\n"
                "- **Plan mode:** Yes\n"
                "- **Prompt:** Use the retro skill.\n",
                encoding="utf-8",
            )
            now = time.time()
            os.utime(older_next, (now - 300, now - 300))

            (newer_repo / ".plans").mkdir()
            newer_next = newer_repo / ".plans" / "next.md"
            newer_next.write_text(
                "- **Next skill:** pr-implement\n"
                "- **Model:** Opus (High)\n"
                "- **Plan mode:** Yes\n"
                "- **Prompt:** Use the pr-implement skill on PR 1.\n",
                encoding="utf-8",
            )
            os.utime(newer_next, (now, now))

            # Text output lists newer before older and summarizes idle repo.
            proc = subprocess.run(
                [sys.executable, str(WF_SCRIPT), "next", "--all", str(root)],
                check=True,
                capture_output=True,
                text=True,
            )
            out = proc.stdout
            self.assertLess(out.index("gamma-newer"), out.index("beta-older"))
            self.assertIn("1 other repo(s) idle: alpha-idle", out)

            # JSON output parses cleanly with active repos first.
            proc_json = subprocess.run(
                [sys.executable, str(WF_SCRIPT), "next", "--all", "--json", str(root)],
                check=True,
                capture_output=True,
                text=True,
            )
            data = json.loads(proc_json.stdout)
            self.assertEqual([d["repo"] for d in data], ["gamma-newer", "beta-older", idle_repo.name])
            self.assertEqual(data[0]["plan_mode"], "Yes")
            self.assertEqual(data[0]["model_options"], self.model_hint("deep"))
            self.assertEqual(data[1]["model_options"], self.model_hint("standard"))
            self.assertEqual(data[1]["plan_mode"], "Yes")
            self.assertEqual(data[2]["status"], "idle")


if __name__ == "__main__":
    unittest.main()
