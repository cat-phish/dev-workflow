import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import wf


class TestWfSetup(unittest.TestCase):
    def run_setup(self, command, repo, *args, terminal=False, answers=()):
        with (
            patch.object(sys, "argv", ["wf", command, str(repo), *args]),
            patch.object(sys.stdin, "isatty", return_value=terminal),
            patch("builtins.input", side_effect=answers) as prompt,
            patch.object(wf, "log"),
        ):
            self.assertEqual(wf.main(), 0)
        return prompt.call_count

    def test_update_keeps_a_locally_changed_script_unless_forced(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".workflow.toml").write_text("version = 1\n")
            (repo / "scripts").mkdir()
            local = repo / "scripts" / "spec.py"
            local.write_text("# local change\n")

            self.run_setup("update", repo)
            self.assertEqual(local.read_text(), "# local change\n")
            self.assertTrue((repo / "scripts" / "loc_ratchet.py").is_file())

            self.run_setup("update", repo, "--force")
            self.assertEqual(local.read_text(), (wf.WORKFLOW_ROOT / "scripts" / "spec.py").read_text())

    def test_first_run_prompts_and_saves_target_for_init_and_adopt(self):
        for command, answer, target in (
            ("init", "1", "local-dev"),
            ("adopt", "2", "testing-branch"),
        ):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp)
                self.assertEqual(self.run_setup(command, repo, terminal=True, answers=("bad", answer)), 2)
                manifest = repo / ".workflow.toml"
                original = manifest.read_text()
                self.assertEqual(tomllib.loads(original)["release"]["manual_test_target"], target)
                self.assertEqual(self.run_setup(command, repo, terminal=True), 0)
                self.assertEqual(manifest.read_text(), original)

    def test_flag_sets_target_without_prompt_and_dry_run_creates_no_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            flag = ("--manual-test-target", "local-dev")
            self.assertEqual(self.run_setup("init", repo, "--dry-run", terminal=True), 0)
            manifest = repo / ".workflow.toml"
            self.assertFalse(manifest.exists())
            self.assertEqual(self.run_setup("init", repo, *flag), 0)
            self.assertEqual(tomllib.loads(manifest.read_text())["release"]["manual_test_target"], "local-dev")

    def test_noninteractive_setup_without_flag_keeps_branch_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self.assertEqual(self.run_setup("adopt", repo), 0)
            self.assertNotIn("release", tomllib.loads((repo / ".workflow.toml").read_text()))
