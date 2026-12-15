"""Exercise onboarding from the shared layout produced by the skills CLI."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class Setup(unittest.TestCase):
    def test_shared_project_install(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve() / "project"
            shared = project / ".agents/skills"
            skills = Path(__file__).resolve().parents[1] / "skills"
            shutil.copytree(skills, shared)
            script = shared / "coding-shorts/scripts/setup.py"

            def run(*options):
                return subprocess.check_output(
                    [sys.executable, script, *options], cwd=project, text=True,
                    env=dict(os.environ, HOME=temp))

            status = run("--status")
            self.assertIn("Cursor coding-shorts  project", status)
            self.assertIn("Codex setup-coding-shorts  project", status)
            self.assertIn("Claude Code coding-shorts  missing", status)
            for _ in range(2):
                run("--project", ".", "--auto")
            self.assertIn("Claude Code coding-shorts  project", run("--status"))
            self.assertEqual((project / "AGENTS.md").read_text().count("## Coding Shorts"), 1)
            if os.name == "posix":
                for folder in (".claude", ".cursor"):
                    linked = project / folder / "skills/coding-shorts/scripts/setup.py"
                    self.assertTrue(linked.samefile(script))
