#!/usr/bin/env python3
"""Tests for `wf completion zsh`."""

from __future__ import annotations

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

WORKFLOW_ROOT = Path(__file__).resolve().parent.parent
WF_SCRIPT = WORKFLOW_ROOT / "scripts" / "wf.py"
sys.path.insert(0, str(WORKFLOW_ROOT / "scripts"))

import wf  # noqa: E402


class ZshCompletionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.script = wf.zsh_completion(wf.build_parser())

    def test_lists_every_subcommand_and_flag(self) -> None:
        self.assertIn("compdef _wf wf", self.script)
        for cmd in ("sync-global", "init", "adopt", "doctor", "models", "next", "overnight", "brief", "completion"):
            self.assertIn(f"'{cmd}:", self.script)
            self.assertIn(f"{cmd})", self.script)
        self.assertIn("'--dry-run[", self.script)
        self.assertIn("(python-react ts-monorepo node minimal)", self.script)
        self.assertIn("(light standard deep)", self.script)

    def test_cli_prints_script(self) -> None:
        out = subprocess.run([sys.executable, str(WF_SCRIPT), "completion", "zsh"],
                             check=True, capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), self.script.strip())

    @unittest.skipUnless(shutil.which("zsh"), "zsh not installed")
    def test_zsh_loads_script(self) -> None:
        res = subprocess.run(
            ["zsh", "-fc", 'autoload -Uz compinit && compinit -u -D && source <(cat) && (( $+functions[_wf] ))'],
            input=self.script, capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
