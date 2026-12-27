import json
import os
import subprocess
import sys
import tempfile
import unittest

from test_area_lint import CLI, INDEX, STORAGE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "memory", "area-hook")


class RepoCase(unittest.TestCase):
    project = None  # the folder the session started in, when it is not the root
    args = ()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.state = os.path.join(self.root, "state")
        self.write("docs/areas/INDEX.md", INDEX)
        self.write("docs/areas/storage.md", STORAGE)
        self.write("docs/areas/cli.md", CLI)
        self.write("src/storage/json_store.py", "")
        self.write("src/cli.py", "")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def run_hook(self, event, tool=None, path=None, session="s1", **extra):
        payload = {"session_id": session, "cwd": self.root, "hook_event_name": event}
        if tool:
            payload["tool_name"] = tool
            key = "notebook_path" if tool == "NotebookEdit" else "file_path"
            payload["tool_input"] = {key: path if os.path.isabs(path) else os.path.join(self.root, path)}
        payload.update(extra)
        env = dict(os.environ, ARIADNE_STATE_DIR=self.state, CLAUDE_PROJECT_DIR=self.project or self.root)
        p = subprocess.run([sys.executable, HOOK, *self.args], input=json.dumps(payload),
                           capture_output=True, text=True, env=env)
        return p.returncode, p.stderr

    def edit(self, path, **kw):
        return self.run_hook("PreToolUse", "Edit", path, **kw)

    def bash(self, command, cwd=None, **kw):
        return self.run_hook("PreToolUse", tool_input={"command": command}, tool_name="Bash",
                             **dict(kw, cwd=cwd or self.root))


class HookCase(RepoCase):
    def test_first_edit_in_an_area_is_held_with_its_entries(self):
        code, err = self.edit("src/storage/json_store.py")
        self.assertEqual(code, 2)
        self.assertIn("storage-1: One JSON file", err)
        self.assertIn("storage-2: Append-only change log", err)
        self.assertIn("Dropped because: Interleaved writers", err)
        self.assertIn("docs/areas/storage.md", err)
        self.assertIn("wait", err)
        self.assertNotIn("cli-1:", err)

    def test_retry_and_later_edits_pass(self):
        self.edit("src/storage/json_store.py")
        self.assertEqual(self.edit("src/storage/json_store.py"), (0, ""))
        self.assertEqual(self.edit("src/storage/other.py"), (0, ""))

    def test_another_area_is_held_separately(self):
        self.edit("src/storage/json_store.py")
        code, err = self.edit("src/cli.py")
        self.assertEqual(code, 2)
        self.assertIn("cli-1", err)

    def test_another_session_is_held_again(self):
        self.edit("src/storage/json_store.py")
        self.assertEqual(self.edit("src/storage/json_store.py", session="s2")[0], 2)

    def test_a_subagent_is_held_separately(self):
        self.edit("src/storage/json_store.py")
        self.assertEqual(self.edit("src/storage/json_store.py", agent_id="a1")[0], 2)
        self.assertEqual(self.edit("src/storage/json_store.py", agent_id="a1")[0], 0)

    def test_write_and_notebook_tools_are_guarded(self):
        self.assertEqual(self.run_hook("PreToolUse", "Write", "src/cli.py")[0], 2)
        self.write("docs/areas/INDEX.md", INDEX.replace("src/cli.py", "nb/*.ipynb"))
        self.assertEqual(self.run_hook("PreToolUse", "NotebookEdit", "nb/a.ipynb", session="s2")[0], 2)

    def test_reading_the_area_file_counts_as_seen(self):
        self.run_hook("PostToolUse", "Read", "docs/areas/storage.md")
        self.assertEqual(self.edit("src/storage/json_store.py"), (0, ""))
        self.assertEqual(self.edit("src/cli.py")[0], 2)

    def test_an_edit_to_the_record_is_linted(self):
        self.write("docs/specs/storage.md", "spec\n")
        self.write("src/models.py", "")
        self.assertEqual(self.run_hook("PostToolUse", "Edit", "docs/areas/cli.md"), (0, ""))
        self.write("docs/areas/cli.md", CLI.replace("Source: PR 7\n", ""))
        code, err = self.run_hook("PostToolUse", "Edit", "docs/areas/cli.md")
        self.assertEqual(code, 2)
        self.assertIn('cli-1: no "Source:" line', err)
        self.assertEqual(self.run_hook("PostToolUse", "Read", "docs/areas/cli.md"), (0, ""))
        self.assertEqual(self.run_hook("PostToolUse", "Edit", "src/cli.py"), (0, ""))

    def test_excluded_paths_pass(self):
        self.write("docs/areas/INDEX.md", INDEX.replace("src/storage/**", "src/storage/**, !src/storage/*_pb2.py"))
        self.assertEqual(self.edit("src/storage/x_pb2.py"), (0, ""))
        self.assertEqual(self.edit("src/storage/json_store.py")[0], 2)

    def test_the_plugin_copy_stands_aside_for_the_repository_copy(self):
        def plugin_edit():
            payload = {"session_id": "p", "cwd": self.root, "hook_event_name": "PreToolUse", "tool_name": "Edit",
                       "tool_input": {"file_path": os.path.join(self.root, "src/cli.py")}}
            env = dict(os.environ, ARIADNE_STATE_DIR=self.state, CLAUDE_PROJECT_DIR=self.root)
            return subprocess.run([sys.executable, HOOK, "--plugin"], input=json.dumps(payload),
                                  capture_output=True, text=True, env=env).returncode
        self.write(".claude/settings.json", '{"hooks": {"PreToolUse": [{"hooks": [{"command": "x/area-hook"}]}]}}')
        self.write(".ariadne/bin/area-hook", "")
        self.assertEqual(plugin_edit(), 0)
        os.remove(os.path.join(self.root, ".claude/settings.json"))
        self.assertEqual(plugin_edit(), 2)

    def test_paths_outside_any_area_pass(self):
        self.assertEqual(self.edit("README.md"), (0, ""))
        self.assertEqual(self.edit("/etc/hosts"), (0, ""))

    def test_edits_to_the_record_itself_pass(self):
        self.write("docs/areas/INDEX.md", INDEX.replace("src/cli.py", "docs/**"))
        self.assertEqual(self.edit("docs/areas/cli.md"), (0, ""))

    def test_an_area_with_no_entries_passes(self):
        self.write("docs/areas/cli.md", "# CLI\n\n## In force\n\n## Tried and dropped\n")
        self.assertEqual(self.edit("src/cli.py"), (0, ""))

    def test_no_index_is_inert(self):
        os.remove(os.path.join(self.root, "docs/areas/INDEX.md"))
        self.assertEqual(self.edit("src/cli.py"), (0, ""))

    def test_a_shell_write_in_an_area_is_held_once(self):
        code, err = self.bash("echo x > src/storage/json_store.py")
        self.assertEqual(code, 2)
        self.assertIn("storage-1: One JSON file", err)
        self.assertIn("This command was held once", err)
        self.assertEqual(self.bash("echo x > src/storage/json_store.py"), (0, ""))
        self.assertEqual(self.edit("src/storage/json_store.py"), (0, ""))

    def test_shell_writes_that_are_held(self):
        for command in ("echo x >> src/cli.py", "printf x | tee -a src/cli.py", "sed -i '' 's/a/b/' src/cli.py",
                        "sed -i.bak -e s/a/b/ src/cli.py", "perl -pi -e 's/a/b/' src/cli.py",
                        "mv src/cli.py src/old_cli.py", "cp README.md src/cli.py", "rm -f src/cli.py",
                        "touch src/cli.py", "cd src && cat > cli.py <<'EOF'\nprint(1) > /dev/null\nEOF",
                        "bash -lc 'echo x > src/cli.py'", "FOO=1 sed -i s/a/b/ src/*.py", "echo x 2>&1 > src/cli.py"):
            with self.subTest(command=command):
                code, err = self.bash(command, session=command)
                self.assertEqual(code, 2, err)
                self.assertIn("cli-1:", err)

    def test_shell_commands_that_only_read_pass(self):
        for command in ("cat src/cli.py", "grep -n x src/cli.py > /dev/null", "sed -n 1p src/cli.py",
                        "sed -n 1p src/cli.py > out.txt", "git diff src/cli.py 2>&1", "cp src/cli.py /tmp/x.py",
                        "echo $X > $Y", "python3 -m unittest"):
            with self.subTest(command=command):
                self.assertEqual(self.bash(command, session=command), (0, ""))

    def test_a_command_that_writes_two_areas_shows_both(self):
        code, err = self.bash("echo x > src/cli.py; echo y > src/storage/json_store.py")
        self.assertEqual(code, 2)
        self.assertIn("src/cli.py, src/storage/json_store.py are in an area", err)
        self.assertIn("cli-1:", err)
        self.assertIn("storage-1:", err)

    def test_a_shell_command_in_a_subfolder_resolves_paths_from_there(self):
        self.assertEqual(self.bash("echo x > cli.py", cwd=os.path.join(self.root, "src"))[0], 2)

    def test_a_shell_write_to_the_record_is_not_held(self):
        self.write("docs/areas/INDEX.md", INDEX.replace("src/cli.py", "docs/**"))
        self.assertEqual(self.bash("echo x >> docs/areas/cli.md"), (0, ""))

    def test_seen_state_lives_in_the_repository_and_is_ignored(self):
        payload = {"session_id": "s1", "cwd": self.root, "hook_event_name": "PreToolUse", "tool_name": "Edit",
                   "tool_input": {"file_path": os.path.join(self.root, "src/cli.py")}}
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        env.pop("ARIADNE_STATE_DIR", None)
        run = lambda: subprocess.run([sys.executable, HOOK], input=json.dumps(payload),
                                     capture_output=True, text=True, env=env).returncode
        seen = os.path.join(self.root, ".ariadne", "state", "seen")
        stale = os.path.join(seen, "stale")
        os.makedirs(seen)
        with open(stale, "w") as f:
            f.write("cli.md")
        os.utime(stale, (0, 0))
        self.assertEqual(run(), 2)
        self.assertEqual(run(), 0)
        self.assertEqual(len(os.listdir(seen)), 1)
        with open(os.path.join(self.root, ".ariadne", "state", ".gitignore")) as f:
            self.assertEqual(f.read(), "*\n")

    def test_compaction_clears_what_was_seen(self):
        self.edit("src/storage/json_store.py")
        self.run_hook("SessionStart", source="compact")
        self.assertEqual(self.edit("src/storage/json_store.py")[0], 2)

    def test_a_plain_session_start_keeps_what_was_seen(self):
        self.edit("src/storage/json_store.py")
        self.run_hook("SessionStart", source="resume")
        self.assertEqual(self.edit("src/storage/json_store.py")[0], 0)

    def test_a_file_in_two_areas_shows_both(self):
        self.write("docs/areas/INDEX.md", INDEX.replace("src/models.py", "src/cli.py"))
        code, err = self.edit("src/cli.py")
        self.assertEqual(code, 2)
        self.assertIn("storage-1", err)
        self.assertIn("cli-1", err)

    def test_a_broken_record_never_blocks(self):
        self.write("docs/areas/INDEX.md", "| [gone](gone.md) | x | src/cli.py |\n")
        self.assertEqual(self.edit("src/cli.py")[0], 0)
        p = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)


class WorktreeCase(RepoCase):
    """A wave's tasks run in worktrees under .ariadne/work, while the session stays where it started."""

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", "init")
        self.tree = self.worktree(".ariadne/work/s/wt/T1")

    def git(self, *args, cwd=None):
        subprocess.run(["git", "-C", cwd or self.root, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True)

    def worktree(self, rel):
        path = os.path.normpath(os.path.join(self.root, rel))
        self.git("worktree", "add", "-q", "--detach", path)
        return path

    def test_an_edit_in_a_worktree_is_held_once(self):
        for tool in ("Edit", "Write"):
            target = os.path.join(self.tree, "src/cli.py")
            code, err = self.run_hook("PreToolUse", tool, target, session=tool)
            self.assertEqual(code, 2)
            self.assertIn("cli-1:", err)
            self.assertIn("src/cli.py is in an area", err)
            self.assertEqual(self.run_hook("PreToolUse", tool, target, session=tool), (0, ""))

    def test_a_shell_write_in_a_worktree_is_held(self):
        for command, cwd in (("echo x > src/cli.py", self.tree),
                             ("echo x > .ariadne/work/s/wt/T1/src/cli.py", self.root),
                             ("cd .ariadne/work/s/wt/T1 && sed -i s/a/b/ src/cli.py", self.root)):
            with self.subTest(command=command):
                code, err = self.bash(command, cwd=cwd, session=command)
                self.assertEqual(code, 2)
                self.assertIn("cli-1:", err)

    def test_a_worktree_outside_the_main_checkout_is_guarded(self):
        with tempfile.TemporaryDirectory() as folder:
            tree = self.worktree(os.path.join(os.path.realpath(folder), "wt"))
            self.assertEqual(self.edit(os.path.join(tree, "src/cli.py"))[0], 2)

    def test_a_worktree_answers_to_its_own_record(self):
        with open(os.path.join(self.tree, "docs/areas/cli.md"), "w") as f:
            f.write(CLI.replace("cli-1:", "cli-9:"))
        self.assertIn("cli-9:", self.edit(os.path.join(self.tree, "src/cli.py"))[1])
        self.assertIn("cli-1:", self.edit("src/cli.py")[1])

    def test_a_worktree_without_a_record_uses_the_main_checkouts(self):
        self.git("rm", "-rq", "docs", cwd=self.tree)
        self.assertIn("cli-1:", self.edit(os.path.join(self.tree, "src/cli.py"))[1])
        self.assertEqual(self.edit("src/cli.py"), (0, ""))

    def test_reading_the_area_file_in_a_worktree_counts_there(self):
        self.run_hook("PostToolUse", "Read", os.path.join(self.tree, "docs/areas/cli.md"))
        self.assertEqual(self.edit(os.path.join(self.tree, "src/cli.py")), (0, ""))

    def test_a_broken_record_in_a_worktree_is_reported(self):
        area = os.path.join(self.tree, "docs/areas/cli.md")
        with open(area, "w") as f:
            f.write("# CLI\n\n## In force\n### cli-1: no date\n")
        code, err = self.run_hook("PostToolUse", "Edit", area)
        self.assertEqual(code, 2)
        self.assertIn("does not pass its checks", err)

    def test_compaction_clears_what_was_seen_in_worktrees(self):
        target = os.path.join(self.tree, "src/cli.py")
        self.edit(target)
        self.run_hook("SessionStart", source="compact")
        self.assertEqual(self.edit(target)[0], 2)

    def test_a_session_started_in_a_subfolder_is_guarded(self):
        self.project = os.path.join(self.root, "src")
        for target in ("src/cli.py", os.path.join(self.tree, "src/cli.py")):
            self.assertEqual(self.edit(target, cwd=self.project)[0], 2)
        self.assertEqual(self.bash("echo x > storage/json_store.py", cwd=self.project)[0], 2)
        self.run_hook("SessionStart", source="compact")
        self.assertEqual(self.edit("src/cli.py")[0], 2)

    def test_the_plugin_copy_stays_when_the_repository_copy_is_not_loaded(self):
        self.write(".claude/settings.json", '{"hooks": {"PreToolUse": "area-hook"}}')
        self.args = ["--plugin"]
        self.assertEqual(self.edit("src/cli.py")[0], 2)  # registered, but there is no script to run
        self.write(".ariadne/bin/area-hook", "")
        self.assertEqual(self.edit("src/cli.py", session="s2")[0], 0)
        self.project = os.path.join(self.root, "src")  # Claude Code does not read the root's settings here
        self.assertEqual(self.edit("src/cli.py", session="s3")[0], 2)

    def test_the_state_leaves_worktrees_clean(self):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        env.pop("ARIADNE_STATE_DIR", None)
        payload = {"session_id": "s1", "cwd": self.root, "hook_event_name": "PreToolUse", "tool_name": "Edit",
                   "tool_input": {"file_path": os.path.join(self.tree, "src/cli.py")}}
        p = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(self.tree, ".ariadne")))
        self.git("worktree", "remove", self.tree)


if __name__ == "__main__":
    unittest.main()
