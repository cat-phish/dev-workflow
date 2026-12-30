#!/usr/bin/env python3
"""Tests for `wf overnight`, run against a fake `claude` on PATH."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
WF_SCRIPT = WORKFLOW_ROOT / "scripts" / "wf.py"
sys.path.insert(0, str(WORKFLOW_ROOT / "scripts"))

import wf  # noqa: E402

# Stands in for `claude -p <prompt> ...`. Each call takes the next line of
# script.txt: done | stuck | block | dirty | limit | push | hang | audit.
FAKE_CLAUDE = r"""#!/usr/bin/env python3
import json, os, pathlib, re, subprocess, sys, time
root = pathlib.Path(os.environ["FAKE_ROOT"])
name = pathlib.Path(sys.argv[0]).name
codex = name == "codex"
prompt = sys.argv[-1] if codex else sys.argv[sys.argv.index("-p") + 1]
with (root / "calls.jsonl").open("a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "harness": name, "nested": "CLAUDECODE" in os.environ}) + "\n")
steps = (root / "script.txt").read_text().split()
step, rest = steps[0], steps[1:]
(root / "script.txt").write_text(" ".join(rest))
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True)
def finish():
    n = re.search(r"PR (\d+)", prompt).group(1)
    p = pathlib.Path(".plans/cycle-current.md")
    p.write_text(re.sub(r"(### PR %s — .*?\*\*Status:\*\* )\S+" % n, r"\1done", p.read_text(), count=1, flags=re.S))
    git("commit", "--allow-empty", "-m", f"PR {n}")
error, result = False, "ok"
if step in ("done", "push"):
    finish()
if step == "push":
    out = git("push", "origin", "dev")
    result = f"push exit {out.returncode}"
if step == "dirty":
    finish()
    pathlib.Path("app.txt").write_text("left over\n")
if step == "block":
    pathlib.Path(".plans/overnight/BLOCKED.md").write_text("Which colour?\n")
if step == "limit":
    error, result = True, "You've hit your usage limit"
if step == "hang":
    time.sleep(60)
if step == "audit":
    d = pathlib.Path(".plans/audits"); d.mkdir(exist_ok=True)
    (d / re.search(r"audits/(\S+\.md)", prompt).group(1)).write_text("fine\n")
if name == "agy":
    print(json.dumps({"conversation_id": "c1", "status": "ERROR" if error else "SUCCESS", "response": result}))
elif codex:
    print(result)
else:
    print(json.dumps({"type": "result", "is_error": error, "result": result, "session_id": "s1"}))
sys.exit(1 if error and name != "agy" else 0)
"""

CYCLE = "# Cycle\n\n" + "\n".join(
    f"### PR {n} — Part {n}\n\n- **Status:** {status}\n- **Branch:** feat/p{n}\n- **Model hint & /plan:** X | No\n- **Resume:**\n"
    for n, status in ((1, "done"), (2, "todo"), (3, "todo"), (4, "todo"))
)


class OvernightTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "demo"
        self.remote = self.root / "remote.git"
        self.git("init", "--bare", "-b", "dev", str(self.remote), cwd=self.root)
        self.git("init", "-b", "dev", str(self.repo), cwd=self.root)
        for key, value in (("user.name", "Test User"), ("user.email", "test@example.com")):
            self.git("config", key, value)
        self.git("remote", "add", "origin", str(self.remote))
        (self.repo / ".gitignore").write_text(".plans/\n")
        (self.repo / ".workflow.toml").write_text("version = 1\n")
        (self.repo / "app.txt").write_text("hello\n")
        self.git("add", ".")
        self.git("commit", "-m", "init")
        (self.repo / ".plans").mkdir()
        self.cycle = self.repo / ".plans" / "cycle-current.md"
        self.cycle.write_text(CYCLE)
        fake = self.root / "bin" / "claude"
        fake.parent.mkdir()
        fake.write_text(FAKE_CLAUDE)
        fake.chmod(0o755)
        for name in ("codex", "agy"):
            fake.with_name(name).symlink_to(fake)

    def git(self, *args: str, cwd: Path | None = None) -> str:
        return subprocess.run(["git", *args], cwd=cwd or self.repo, check=True, capture_output=True, text=True).stdout

    def run_wf(self, script: str, *args: str) -> subprocess.CompletedProcess[str]:
        (self.root / "script.txt").write_text(script)
        env = {**os.environ, "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}", "FAKE_ROOT": str(self.root), "CLAUDECODE": "1"}
        return subprocess.run(
            [sys.executable, str(WF_SCRIPT), "overnight", str(self.repo), "--min-free-gb", "0", *args],
            env=env, capture_output=True, text=True, timeout=60,
        )

    def calls(self) -> list[str]:
        path = self.root / "calls.jsonl"
        return path.read_text().splitlines() if path.is_file() else []

    def report(self) -> str:
        return (self.repo / ".plans" / "overnight" / "report.md").read_text()

    def test_runs_each_open_pr_in_its_own_session_up_to_the_last_one_asked_for(self) -> None:
        res = self.run_wf("done done", "--until", "3")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(len(self.calls()), 2)
        self.assertIn("PR 2", self.calls()[0])
        self.assertIn("PR 3", self.calls()[1])
        self.assertNotIn('"nested": true', "\n".join(self.calls()))
        self.assertIn("PR 3", self.report())

    def test_audit_runs_last_and_must_leave_an_audit_file(self) -> None:
        self.assertEqual(self.run_wf("done audit", "--until", "2", "--audit").returncode, 0)
        self.assertIn("slop-audit", self.calls()[-1])
        self.assertIn('"harness": "codex"', self.calls()[-1])
        self.assertEqual(self.run_wf("stuck", "--until", "2", "--audit").returncode, 1)

    def test_two_audits_by_different_harnesses_write_their_own_files(self) -> None:
        res = self.run_wf("done audit audit", "--until", "2", "--audit", "claude,codex")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn('"harness": "claude"', self.calls()[1])
        self.assertIn('"harness": "codex"', self.calls()[2])
        self.assertEqual(len(list((self.repo / ".plans" / "audits").glob("*-cycle-audit-*.md"))), 2)
        self.assertNotEqual(self.run_wf("done", "--audit", "gemini").returncode, 0)

    def test_codex_can_run_the_prs_and_the_default_audit_is_then_claudes(self) -> None:
        self.assertEqual(self.run_wf("done audit", "--until", "2", "--harness", "codex", "--audit").returncode, 0)
        self.assertIn('"harness": "codex"', self.calls()[0])
        self.assertIn('"harness": "claude"', self.calls()[1])

    def test_antigravity_audits_but_does_not_run_prs(self) -> None:
        self.assertEqual(self.run_wf("done audit", "--until", "2", "--audit", "antigravity").returncode, 0)
        self.assertIn('"harness": "agy"', self.calls()[1])
        self.assertEqual(self.run_wf("limit", "--until", "2", "--audit", "antigravity", "--limit-waits", "0").returncode, 1)
        self.assertNotEqual(self.run_wf("done", "--harness", "antigravity").returncode, 0)

    def test_a_check_that_passes_the_second_time_needs_no_repair(self) -> None:
        flaky = f"test -e {self.root}/seen || {{ touch {self.root}/seen; false; }}"
        self.assertEqual(self.run_wf("done", "--until", "2", "--check", flaky).returncode, 0)
        self.assertEqual(len(self.calls()), 1)

    def test_an_unfinished_pr_gets_another_session_then_stops_the_run(self) -> None:
        self.assertEqual(self.run_wf("stuck done", "--until", "2").returncode, 0)
        self.cycle.write_text(CYCLE)
        res = self.run_wf("stuck stuck stuck done", "--until", "3")
        self.assertEqual(res.returncode, 1)
        self.assertEqual(len(self.calls()), 2 + 3)
        self.assertIn("still 'todo'", self.report())

    def test_a_question_stops_the_run_and_a_new_run_waits_for_the_answer(self) -> None:
        res = self.run_wf("block done", "--until", "3")
        self.assertEqual(res.returncode, 1)
        self.assertEqual(len(self.calls()), 1)
        self.assertIn("Which colour?", self.report())
        self.assertNotEqual(self.run_wf("done", "--until", "3").returncode, 0)
        self.assertEqual(len(self.calls()), 1)

    def test_leftover_changes_count_as_unfinished(self) -> None:
        res = self.run_wf("dirty stuck stuck", "--until", "2")
        self.assertEqual(res.returncode, 1)
        self.assertIn("uncommitted", self.report())

    def test_a_failing_check_gets_a_repair_session(self) -> None:
        res = self.run_wf("done stuck stuck", "--until", "2", "--check", "echo broken-test; false")
        self.assertEqual(res.returncode, 1)
        self.assertIn("broken-test", self.calls()[1])

    def test_usage_limits_wait_without_using_up_a_session(self) -> None:
        res = self.run_wf("limit limit limit limit done", "--until", "2", "--limit-wait-minutes", "0")
        self.assertEqual(res.returncode, 0, res.stdout)

    def test_a_push_never_reaches_the_remote(self) -> None:
        self.assertEqual(self.run_wf("push", "--until", "2").returncode, 0)
        self.assertEqual(self.git("branch", cwd=self.remote).strip(), "")

    def test_a_hung_session_is_stopped(self) -> None:
        res = self.run_wf("hang done", "--until", "2", "--timeout-minutes", "0.02")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_refuses_to_start_in_an_unsafe_state(self) -> None:
        self.assertNotEqual(self.run_wf("done", "--min-free-gb", "999999").returncode, 0)
        self.git("switch", "-c", "feat/other")
        self.assertNotEqual(self.run_wf("done").returncode, 0)
        self.git("switch", "dev")
        (self.repo / "app.txt").write_text("mine\n")
        self.assertNotEqual(self.run_wf("done").returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_stop_file_ends_the_run_before_the_next_pr(self) -> None:
        (self.repo / ".plans" / "overnight").mkdir()
        (self.repo / ".plans" / "overnight" / "STOP").touch()
        self.assertEqual(self.run_wf("done").returncode, 1)
        self.assertEqual(self.calls(), [])

    def test_reads_the_result_with_other_output_around_it(self) -> None:
        want = {"type": "result", "is_error": False, "result": 'a {"b": 1}'}
        for text in (json.dumps(want), f"warning: x\n{json.dumps(want)}\nbye", json.dumps([{"type": "system"}, want])):
            self.assertEqual(wf.overnight_result(text), want)
        self.assertEqual(wf.overnight_result("no json"), {})

    def test_dry_run_starts_nothing(self) -> None:
        res = self.run_wf("done", "--until", "3", "--dry-run")
        self.assertEqual(res.returncode, 0)
        self.assertIn("PR 2", res.stdout)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
