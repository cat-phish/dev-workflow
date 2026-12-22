import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def spec_text(spec_id, status="Implemented", milestone="M2", behavior="", tasks="- [x] done"):
    behavior = behavior or f"- {spec_id[2:]}-1: It MUST work."
    return (
        f"# {spec_id}: Example\nStatus: {status}\nMilestone: {milestone}\n"
        f"\n## Context\n\n## Behavior\n{behavior}\n\n## Interfaces\n\n## Examples\n"
        "\n## Extensibility\n\n## Security & safety\n\n## Non-goals\n\n## Open questions\n"
        f"\n## Tasks\n{tasks}\n"
    )


class ScriptTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "scripts").mkdir()
        for name in ("spec.py", "loc_ratchet.py"):
            shutil.copyfile(SCRIPTS / name, self.root / "scripts" / name)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_script(self, name, *args):
        return subprocess.run(
            [sys.executable, "-B", str(self.root / "scripts" / name), *args],
            cwd=self.root, capture_output=True, text=True,
        )


class TestSpec(ScriptTest):
    def lint(self, specs, rows=None, config=""):
        shutil.rmtree(self.root / "docs", ignore_errors=True)
        self.write(".workflow.toml", "[specs]\ncheck_overview = " + ("true" if rows else "false") + "\n" + config)
        for rel, text in specs.items():
            self.write(f"docs/specs/{rel}", text)
        if rows:
            self.write("docs/specs/000-overview.md", "# OVERVIEW: Index\nStatus: Draft\nMilestone: M0\n" + rows)
        return self.run_script("spec.py", "lint")

    def test_lint_rejects_template_drift(self):
        a = {"features/F-A.md": spec_text("F-A")}
        both = {**a, "core/C-A.md": spec_text("C-A")}
        swapped = spec_text("F-A").replace("## Examples\n\n## Extensibility", "## Extensibility\n\n## Examples")
        cases = [
            ({"features/F-A.md": swapped}, "sections out of order"),
            ({"features/F-A.md": spec_text("F-A") + "\n## Notes\n"}, "unknown sections"),
            (both, "behavior prefix A collides"),
            (both, "behavior A-1 also defined in"),
            ({"features/F-A.md": spec_text("F-A", tasks="- [ ] todo")}, "1 unticked task"),
            ({"features/F-A.md": spec_text("F-A", status="Approved", behavior="None yet.")},
             "requires at least one behavior"),
        ]
        for specs, error in cases:
            with self.subTest(error=error):
                result = self.lint(specs, config="strict = true\n")
                self.assertEqual(result.returncode, 1)
                self.assertIn(error, result.stderr)

    def test_template_rules_are_off_by_default(self):
        text = spec_text("F-A", behavior="None yet.", tasks="- [ ] todo") + "\n## Notes\n"
        result = self.lint({"features/F-A.md": text})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_milestones_are_only_checked_when_configured(self):
        specs = {"features/F-A.md": spec_text("F-A", milestone="v2.0")}
        result = self.lint(specs)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.lint(specs, config='milestones = ["M0"]\n')
        self.assertIn("Milestone 'v2.0'", result.stderr)

    def test_lint_rejects_overview_drift(self):
        specs = {f"features/{i}.md": spec_text(i, behavior=f"- {i[2:]}-1: x") for i in ("F-A", "F-B")}
        good_b = "| [F-B](features/F-B.md) | B | 8 | M2 | Implemented |\n"
        for target, milestone, error in (
            ("[F-A](features/F-B.md)", "M2", "wrong link for F-A"),
            ("[F-A](features/F-A.md)", "M1", "milestone mismatch for F-A"),
            ("[F-GONE](features/F-B.md)", "M2", "no spec file for F-GONE"),
        ):
            with self.subTest(error=error):
                result = self.lint(specs, rows=f"| {target} | A | 8 | {milestone} | Implemented |\n" + good_b)
                self.assertEqual(result.returncode, 1)
                self.assertIn(error, result.stderr)

    def test_reads_lettered_and_annotated_behaviors(self):
        specs = {
            "features/F-A.md": spec_text(
                "F-A",
                behavior="- A-1: one\n- A-1a: lettered\n- A-2 (added 2026-01-01): noted\n"
                "- A-2b (author): both\n- B-1 (amended): changes another spec",
            ),
            "features/F-B.md": spec_text("F-B", behavior="- B-1: original"),
        }
        result = self.lint(specs)
        self.assertEqual(result.returncode, 0, result.stderr)
        for bid, text in {"A-1a": "lettered", "a_2": "noted", "A-2b": "both", "B-1": "original"}.items():
            self.assertIn(text, self.run_script("spec.py", "behavior", bid).stdout)

    def test_backlog_defaults_to_root_backlog_md(self):
        self.write("BACKLOG.md", "## Ideas\n- not a valid entry\n")
        result = self.run_script("spec.py", "lint")
        self.assertIn("BACKLOG.md", result.stdout + result.stderr)

    def test_backlog_priority_is_optional_and_defaults_to_medium(self):
        self.write(
            "BACKLOG.md",
            "## Ideas\n"
            "- B-001 [idea] [high] (2026-12-18, from session) Urgent.\n"
            "- B-002 [idea] (2026-12-18, from session) No tag.\n"
            "- B-003 [bug] [low] (2026-12-18, from session) Later.\n",
        )
        self.assertEqual(self.run_script("spec.py", "lint").returncode, 0)
        listed = self.run_script("spec.py", "backlog", "--priority", "medium").stdout
        self.assertIn("B-002", listed)
        self.assertNotIn("B-001", listed)
        self.write("BACKLOG.md", "## Ideas\n- B-001 [idea] [urgent] (2026-12-18, from session) Bad.\n")
        self.assertIn("priority [urgent]", self.run_script("spec.py", "lint").stderr)


class TestLocRatchet(ScriptTest):
    def ratchet(self, config):
        self.write(".workflow.toml", config)
        return self.run_script("loc_ratchet.py")

    def test_cap_comes_from_workflow_toml(self):
        self.write("long.py", "a = 1\nb = 2\nc = 3\n")
        self.assertIn("NEW over cap (3 > 2): long.py", self.ratchet("[ratchet]\nmax_lines = 2\n").stdout)

    def test_skips_agent_worktrees_and_configured_generated_files(self):
        self.write(".claude/worktrees/x/long.py", "a\nb\nc\n")
        self.write("src/api/schema.d.ts", "a\nb\nc\n")
        result = self.ratchet("[ratchet]\nmax_lines = 2\n")
        self.assertNotIn(".claude", result.stdout)
        self.assertIn("src/api/schema.d.ts", result.stdout)
        result = self.ratchet('[ratchet]\nmax_lines = 2\ngenerated = ["src/api/schema.d.ts"]\n')
        self.assertNotIn("src/api/schema.d.ts", result.stdout)

    def test_skips_exempt_files(self):
        self.write("big.py", "a\nb\nc\n")
        result = self.ratchet('[ratchet]\nmax_lines = 2\nexempt = ["big.py"]\n')
        self.assertNotIn("big.py", result.stdout)


if __name__ == "__main__":
    unittest.main()
