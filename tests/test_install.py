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

    def run_command(self, command):
        event = {"session_id": "s1", "cwd": self.root, "hook_event_name": "PreToolUse",
                 "tool_name": "Edit", "tool_input": {"file_path": self.path("src/a.py")}}
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        return subprocess.run(["sh", "-c", command], input=json.dumps(event), capture_output=True,
                              text=True, cwd=self.root, env=env)

    def commands(self, rel):
        hooks = json.loads(self.read(rel))["hooks"]
        return [h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]]

    def test_a_missing_script_lets_edits_through(self):
        self.install("--gigacode", "--codex")
        shutil.rmtree(self.path(".ariadne/bin"))
        for rel in (".claude/settings.json", ".gigacode/settings.json", ".codex/hooks.json"):
            commands = self.commands(rel)
            self.assertEqual(len(commands), 3)
            for command in commands:
                p = self.run_command(command)
                self.assertEqual((p.returncode, p.stderr), (0, ""), rel)

    def test_the_plugin_commands_let_edits_through_without_their_scripts(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            hooks = json.load(f)["hooks"]
        for command in [h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]]:
            p = subprocess.run(["sh", "-c", command], input="{}", capture_output=True, text=True,
                               env=dict(os.environ, CLAUDE_PLUGIN_ROOT=self.path("gone")))
            self.assertEqual((p.returncode, p.stderr), (0, ""), command)

    def test_a_second_run_guards_older_commands_and_keeps_edited_ones(self):
        self.install("--gigacode", "--codex")
        in_toplevel = 'python3 "$(git rev-parse --show-toplevel)/.ariadne/bin/{}" area'
        older = {".claude/settings.json": 'python3 "$CLAUDE_PROJECT_DIR/.ariadne/bin/area-hook"',
                 ".gigacode/settings.json": in_toplevel.format("gigacode-hook"),
                 ".codex/hooks.json": in_toplevel.format("codex-hook")}
        current = {rel: self.read(rel) for rel in older}
        for rel, command in older.items():
            settings = json.loads(current[rel])
            for groups in settings["hooks"].values():
                groups[0]["hooks"][0]["command"] = command
            with open(self.path(rel), "w") as f:
                json.dump(settings, f)
        self.install()
        for rel in older:
            self.assertEqual(json.loads(self.read(rel)), json.loads(current[rel]), rel)
        mine = json.loads(current[".claude/settings.json"])
        mine["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = "uv run .ariadne/bin/area-hook"
        with open(self.path(".claude/settings.json"), "w") as f:
            json.dump(mine, f)
        self.install()
        self.assertIn("uv run .ariadne/bin/area-hook", self.commands(".claude/settings.json"))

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
