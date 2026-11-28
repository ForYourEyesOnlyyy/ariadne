import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALL = os.path.join(ROOT, "memory", "install")


class InstallCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        subprocess.run(["git", "init", "-q", self.root], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, rel):
        return os.path.join(self.root, rel)

    def read(self, rel):
        with open(self.path(rel)) as f:
            return f.read()

    def install(self, *args):
        p = subprocess.run([sys.executable, INSTALL, self.root, *args], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def hook_commands(self):
        with open(self.path(".claude/settings.json")) as f:
            hooks = json.load(f)["hooks"]
        return [h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]]

    def test_fresh_install(self):
        self.install()
        for rel in (".ariadne/bin/area-hook", ".ariadne/bin/area-lint", ".ariadne/bin/areas.py",
                    "docs/areas/INDEX.md", "docs/areas/README.md", ".git/hooks/pre-commit"):
            self.assertTrue(os.path.exists(self.path(rel)), rel)
        self.assertTrue(os.access(self.path(".git/hooks/pre-commit"), os.X_OK))
        self.assertEqual(len(self.hook_commands()), 3)
        self.assertFalse(os.path.exists(self.path(".ariadne/config.yaml")))
        lint = subprocess.run([sys.executable, self.path(".ariadne/bin/area-lint"), "--root", self.root])
        self.assertEqual(lint.returncode, 0)

    def test_second_run_changes_nothing_and_keeps_the_record(self):
        self.install()
        with open(self.path("docs/areas/INDEX.md"), "a") as f:
            f.write("| [cli](cli.md) | output | src/cli.py |\n")
        before = self.read(".claude/settings.json")
        self.install()
        self.assertEqual(self.read(".claude/settings.json"), before)
        self.assertIn("cli.md", self.read("docs/areas/INDEX.md"))

    def test_existing_settings_and_hooks_are_kept(self):
        os.makedirs(self.path(".claude"))
        with open(self.path(".claude/settings.json"), "w") as f:
            json.dump({"permissions": {"allow": ["Bash(ls:*)"]},
                       "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mine"}]}]}}, f)
        with open(self.path(".git/hooks/pre-commit"), "w") as f:
            f.write("#!/bin/sh\necho mine\n")
        out = self.install()
        with open(self.path(".claude/settings.json")) as f:
            settings = json.load(f)
        self.assertEqual(settings["permissions"], {"allow": ["Bash(ls:*)"]})
        self.assertIn("mine", self.hook_commands())
        self.assertEqual(len(self.hook_commands()), 4)
        self.assertIn("echo mine", self.read(".git/hooks/pre-commit"))
        self.assertIn("pre-commit", out)

    def test_custom_areas_folder(self):
        self.install("--areas", "docs/decisions")
        self.assertTrue(os.path.exists(self.path("docs/decisions/INDEX.md")))
        self.assertIn("areas: docs/decisions", self.read(".ariadne/config.yaml"))

    def test_pre_commit_blocks_a_broken_record(self):
        self.install()
        with open(self.path("docs/areas/INDEX.md"), "a") as f:
            f.write("| [cli](cli.md) | output | src/cli.py |\n")
        p = subprocess.run([self.path(".git/hooks/pre-commit")], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("cli.md does not exist", p.stdout)


if __name__ == "__main__":
    unittest.main()
