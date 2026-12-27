import json
import os
import shutil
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
                    ".ariadne/bin/area-merge", ".ariadne/bin/area-sync",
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

    def test_a_second_run_adds_bash_to_an_older_matcher(self):
        self.install()
        settings = json.loads(self.read(".claude/settings.json"))
        settings["hooks"]["PreToolUse"][0]["matcher"] = "Edit|Write|MultiEdit|NotebookEdit"
        with open(self.path(".claude/settings.json"), "w") as f:
            json.dump(settings, f)
        self.install()
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertEqual(settings["hooks"]["PreToolUse"][0]["matcher"], "Edit|Write|MultiEdit|NotebookEdit|Bash")
        self.assertEqual(len(self.hook_commands()), 3)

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

    def test_in_a_linked_worktree_the_hook_goes_to_the_shared_hooks_folder(self):
        g = ["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(g + ["commit", "-q", "--allow-empty", "-m", "init"], check=True)
        tree = os.path.join(self.root, "wt")
        subprocess.run(g + ["worktree", "add", "-q", tree], check=True, capture_output=True)
        p = subprocess.run([sys.executable, INSTALL, tree], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.exists(self.path(".git/hooks/pre-commit")))
        # the main checkout has no record: the shared hook must let its commits through
        ok = subprocess.run([self.path(".git/hooks/pre-commit")], cwd=self.root)
        self.assertEqual(ok.returncode, 0)

    def test_pre_commit_framework_gets_a_snippet_and_no_git_hook(self):
        with open(self.path(".pre-commit-config.yaml"), "w") as f:
            f.write("repos: []\n")
        out = self.install()
        self.assertIn("ACTION", out)
        self.assertIn("ariadne-area-lint", out)
        self.assertFalse(os.path.exists(self.path(".git/hooks/pre-commit")))

    def test_ignored_settings_file_is_reported(self):
        with open(self.path(".gitignore"), "w") as f:
            f.write(".claude/\n")
        self.assertIn("ignored by git", self.install())
        os.remove(self.path(".gitignore"))
        self.assertNotIn("ignored by git", self.install())

    def test_vendored_scripts_survive_a_strict_host_linter(self):
        if not shutil.which("ruff"):
            self.skipTest("ruff is not installed")
        with open(self.path("pyproject.toml"), "w") as f:
            f.write('[tool.ruff]\nline-length = 100\n[tool.ruff.lint]\nselect = ["E", "F", "I", "B", "UP", "SIM"]\n')
        self.install()
        files = [self.path(".ariadne/bin/" + n) for n in ("area-hook", "area-lint", "area-merge", "area-sync", "areas.py")]
        for command in (["ruff", "check"], ["ruff", "format", "--check"]):
            p = subprocess.run(command + files, cwd=self.root, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
