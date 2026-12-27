"""GigaCode support: the hook adapter in gigacode/hook, its installer, and memory/install --gigacode.

The adapter is fed the events GigaCode CLI sends (Qwen Code's hook format, with GigaCode's
tool names), the way GigaCode runs a command hook: JSON on stdin, the session folder as cwd.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

from test_area_lint import CLI, INDEX, STORAGE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "gigacode", "hook")
GC_INSTALL = os.path.join(ROOT, "gigacode", "install")
MEMORY_INSTALL = os.path.join(ROOT, "memory", "install")
EXECUTOR = os.path.join(ROOT, "skills", "ariadne", "prompts", "executor.md")


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.state = os.path.join(self.root, "state")
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.write("docs/areas/INDEX.md", INDEX)
        self.write("docs/areas/storage.md", STORAGE)
        self.write("docs/areas/cli.md", CLI)
        self.write("src/storage/json_store.py", "")
        self.write("src/cli.py", "")

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), "w") as f:
            f.write(text)

    def env(self):
        # GigaCode sets CLAUDE_PROJECT_DIR to the session folder; the adapter must not trust it.
        return dict(os.environ, ARIADNE_STATE_DIR=self.state, CLAUDE_PROJECT_DIR="/nonexistent")

    def fire(self, event, kind="area", hook=HOOK, cwd=None):
        event = dict({"session_id": "s1", "cwd": cwd or self.root}, **event)
        p = subprocess.run([sys.executable, hook, kind], input=json.dumps(event), capture_output=True,
                           text=True, cwd=cwd or self.root, env=self.env(), timeout=60)
        return p.returncode, p.stdout, p.stderr

    def before(self, tool, **tool_input):
        return self.fire({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input})

    def after(self, tool, **tool_input):
        return self.fire({"hook_event_name": "PostToolUse", "tool_name": tool, "tool_input": tool_input,
                          "tool_response": {"llmContent": "ok", "returnDisplay": "ok"}})


class HookCase(RepoCase):
    def test_first_edit_in_an_area_is_held_with_its_entries(self):
        code, _, err = self.before("edit", file_path=self.path("src/storage/json_store.py"),
                                   old_string="a", new_string="b")
        self.assertEqual(code, 2)
        self.assertIn("storage-1: One JSON file", err)
        self.assertNotIn("cli-1:", err)

    def test_retry_passes_and_other_areas_are_held_separately(self):
        target = self.path("src/storage/json_store.py")
        self.assertEqual(self.before("write_file", file_path=target, content="")[0], 2)
        self.assertEqual(self.before("write_file", file_path=target, content="")[0], 0)
        code, _, err = self.before("edit", file_path=self.path("src/cli.py"))
        self.assertEqual(code, 2)
        self.assertIn("cli-1:", err)

    def test_reading_the_area_file_counts_as_seen(self):
        for name in ("file_path", "absolute_path"):
            with self.subTest(name=name):
                self.state = os.path.join(self.root, "state-" + name)
                code, out, _ = self.after("read_file", **{name: self.path("docs/areas/storage.md")})
                self.assertEqual((code, out), (0, ""))
                self.assertEqual(self.before("edit", file_path=self.path("src/storage/json_store.py"))[0], 0)

    def test_session_started_in_a_subfolder_finds_the_repository(self):
        code, _, err = self.fire({"hook_event_name": "PreToolUse", "tool_name": "edit",
                                  "tool_input": {"file_path": self.path("src/cli.py")}}, cwd=self.path("src"))
        self.assertEqual(code, 2)
        self.assertIn("cli-1:", err)

    def test_compaction_shows_entries_again(self):
        target = self.path("src/cli.py")
        self.assertEqual(self.before("edit", file_path=target)[0], 2)
        self.fire({"hook_event_name": "SessionStart", "source": "compact"})
        self.assertEqual(self.before("edit", file_path=target)[0], 2)

    def test_a_broken_record_edit_is_reported_as_context_not_as_a_failure(self):
        self.write("docs/areas/cli.md", "# CLI\n\n## In force\n### cli-1: no date\n")
        code, out, _ = self.after("edit", file_path=self.path("docs/areas/cli.md"))
        self.assertEqual(code, 0)
        result = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(result["hookEventName"], "PostToolUse")
        self.assertIn("does not pass its checks", result["additionalContext"])

    def test_no_record_means_no_hold(self):
        os.remove(self.path("docs/areas/INDEX.md"))
        self.assertEqual(self.before("edit", file_path=self.path("src/cli.py"))[0], 0)

    def test_other_tools_pass(self):
        self.assertEqual(self.before("run_shell_command", command="rm -rf src")[0], 0)

    def test_an_edit_in_a_worktree_is_held(self):
        g = ["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@t"]
        tree = self.path(".ariadne", "work", "s", "wt", "T1")
        for args in (["add", "-A"], ["commit", "-qm", "init"], ["worktree", "add", "-q", "--detach", tree]):
            subprocess.run(g + args, check=True, capture_output=True)
        code, _, err = self.before("edit", file_path=os.path.join(tree, "src/cli.py"))
        self.assertEqual(code, 2)
        self.assertIn("cli-1:", err)

    def test_checkout_copy_stays_when_the_repository_copy_has_no_script(self):
        subprocess.run([sys.executable, MEMORY_INSTALL, self.root, "--gigacode"], check=True, capture_output=True)
        os.remove(self.path(".ariadne", "bin", "gigacode-hook"))
        self.assertEqual(self.before("edit", file_path=self.path("src/cli.py"))[0], 2)

    def test_checkout_copy_stands_aside_for_the_repository_copy(self):
        subprocess.run([sys.executable, MEMORY_INSTALL, self.root, "--gigacode"], check=True, capture_output=True)
        self.assertEqual(self.before("edit", file_path=self.path("src/cli.py"))[0], 0)
        vendored = self.path(".ariadne", "bin", "gigacode-hook")
        code, _, err = self.fire({"hook_event_name": "PreToolUse", "tool_name": "edit", "session_id": "s2",
                                  "tool_input": {"file_path": self.path("src/cli.py")}}, hook=vendored)
        self.assertEqual(code, 2)
        self.assertIn("cli-1:", err)

    def test_registered_repository_command_runs_from_a_subfolder(self):
        subprocess.run([sys.executable, MEMORY_INSTALL, self.root, "--gigacode"], check=True, capture_output=True)
        with open(self.path(".gigacode", "settings.json")) as f:
            command = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        event = {"session_id": "s3", "cwd": self.path("src"), "hook_event_name": "PreToolUse",
                 "tool_name": "write_file", "tool_input": {"file_path": self.path("src/cli.py")}}
        p = subprocess.run(["sh", "-c", command], input=json.dumps(event), capture_output=True, text=True,
                           cwd=self.path("src"), env=self.env(), timeout=60)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("cli-1:", p.stderr)

    def events(self, slug):
        with open(self.path(".ariadne", "work", slug, "events.jsonl")) as f:
            return [json.loads(l) for l in f if l.strip()]

    def test_an_edit_after_the_brief_moves_a_quick_run_on(self):
        self.write(".ariadne/work/q/ledger.md", "mode: quick\nstep: brief (2026-12-04T10:00:00Z)\n")
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "replace",
                   "tool_input": {"file_path": self.path("src/cli.py")}}, kind="progress")
        with open(self.path(".ariadne/work/q/ledger.md")) as f:
            self.assertEqual([l.split()[1] for l in f if l.startswith("step:")], ["brief", "build"])

    def test_subagent_dispatch_and_reply_are_logged(self):
        self.write(".ariadne/work/rate/ledger.md", "")
        prompt = "{}\nnote: {}\ntask: T2".format(EXECUTOR, self.path(".ariadne/work/rate/note.md"))
        call = {"tool_name": "agent", "tool_use_id": "call-7",
                "tool_input": {"subagent_type": "ariadne-executor", "description": "T2", "prompt": prompt}}
        self.fire(dict(call, hook_event_name="PreToolUse"), kind="progress")
        self.fire(dict(call, hook_event_name="PostToolUse",
                       tool_response={"llmContent": [{"text": "DONE\nreport: x"}], "returnDisplay": "done"}),
                  kind="progress")
        events = self.events("rate")
        self.assertEqual([e["event"] for e in events], ["dispatch", "reply"])
        self.assertEqual(events[0]["role"], "executor")
        self.assertEqual(events[0]["task"], "T2")
        self.assertEqual(events[1]["status"], "DONE")
        self.assertEqual(events[1]["id"], "call-7")

    def test_background_agent_reply_is_logged_when_it_stops(self):
        # Qwen Code 0.29 starts named agents in the background, as seen in a live session.
        self.write(".ariadne/work/rate/ledger.md", "")
        prompt = "{}\ntask: T3".format(EXECUTOR)
        call = {"tool_name": "agent", "tool_use_id": "toolu_9",
                "tool_input": {"subagent_type": "ariadne-executor", "description": "T3", "prompt": prompt}}
        launched = ("Background agent launched successfully.\ntask_id: ariadne-executor-call_6_95401 (internal ID)\n"
                    "The agent is working in the background.")
        self.fire(dict(call, hook_event_name="PreToolUse"), kind="progress")
        self.fire(dict(call, hook_event_name="PostToolUse", tool_response={"llmContent": launched}), kind="progress")
        self.assertEqual([e["event"] for e in self.events("rate")], ["dispatch", "launch"])
        self.fire({"hook_event_name": "SubagentStop", "agent_id": "ariadne-executor-call_6_95401",
                   "agent_type": "ariadne-executor", "last_assistant_message": "BLOCKED\nthe note is wrong"},
                  kind="progress")
        events = self.events("rate")
        self.assertEqual([e["event"] for e in events], ["dispatch", "launch", "reply"])
        self.assertEqual(events[2]["status"], "BLOCKED")
        self.assertEqual(events[2]["id"], "toolu_9")
        self.assertEqual(events[2]["task"], "T3")


class InstallCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.target = os.path.join(self.tmp.name, "gigacode")

    def tearDown(self):
        self.tmp.cleanup()

    def run_install(self, *args):
        p = subprocess.run([sys.executable, GC_INSTALL, "--config-dir", self.target, *args],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def read(self, *parts):
        with open(os.path.join(self.target, *parts)) as f:
            return f.read()

    def settings(self):
        return json.loads(self.read("settings.json"))

    def test_installs_skills_agents_and_hooks(self):
        self.run_install()
        for name in ("ariadne", "ariadne-onboard"):
            link = os.path.join(self.target, "skills", name)
            self.assertTrue(os.path.islink(link))
            self.assertTrue(os.path.exists(os.path.join(link, "SKILL.md")))
        for role in ("scout", "executor", "checker", "verifier", "reviewer"):
            agent = self.read("agents", "ariadne-{}.md".format(role))
            self.assertTrue(agent.startswith("---\nname: ariadne-{}\n".format(role)))
            self.assertIn("first line of your instructions", agent)
        hooks = self.settings()["hooks"]
        self.assertEqual(sorted(hooks), ["PostToolUse", "PreToolUse", "SessionStart", "SubagentStop"])
        self.assertIn(HOOK, hooks["PreToolUse"][0]["hooks"][0]["command"])
        self.assertIn("write_file", hooks["PreToolUse"][0]["matcher"])

    def test_read_only_roles_get_read_only_tools(self):
        self.run_install()
        verifier = self.read("agents", "ariadne-verifier.md")
        for tool in ("read_file", "grep_search", "glob", "run_shell_command"):
            self.assertIn("  - " + tool, verifier)
        self.assertNotIn("write_file", verifier)
        self.assertNotIn("tools:", self.read("agents", "ariadne-executor.md"))

    def test_models_by_tier(self):
        self.run_install()
        self.assertIn("model: fast", self.read("agents", "ariadne-scout.md"))
        self.assertIn("model: inherit", self.read("agents", "ariadne-checker.md"))
        self.run_install("--cheap", "GigaChat-2", "--mid", "GigaChat-2-Pro")
        self.assertIn("model: GigaChat-2\n", self.read("agents", "ariadne-scout.md"))
        self.assertIn("model: GigaChat-2-Pro", self.read("agents", "ariadne-checker.md"))
        self.assertIn("model: inherit", self.read("agents", "ariadne-reviewer.md"))

    def test_keeps_other_settings_and_hooks(self):
        os.makedirs(self.target)
        theirs = {"matcher": "^run_shell_command$", "hooks": [{"type": "command", "command": "audit"}]}
        with open(os.path.join(self.target, "settings.json"), "w") as f:
            json.dump({"model": {"name": "x"}, "hooks": {"PreToolUse": [theirs]}}, f)
        self.run_install()
        self.run_install()
        settings = self.settings()
        self.assertEqual(settings["model"], {"name": "x"})
        self.assertEqual(len(settings["hooks"]["PreToolUse"]), 3)
        self.assertEqual(settings["hooks"]["PreToolUse"][0], theirs)
        self.run_install("--uninstall")
        self.assertEqual(self.settings(), {"model": {"name": "x"}, "hooks": {"PreToolUse": [theirs]}})

    def test_settings_that_are_not_plain_json_are_left_alone(self):
        os.makedirs(self.target)
        text = '{\n  // mine\n  "model": {}\n}\n'
        with open(os.path.join(self.target, "settings.json"), "w") as f:
            f.write(text)
        out = self.run_install()
        self.assertIn("ACTION", out)
        self.assertEqual(self.read("settings.json"), text)

    def test_notes_when_hooks_may_be_off(self):
        self.assertIn("hooksConfig", self.run_install())
        with open(os.path.join(self.target, "settings.json"), "w") as f:
            json.dump({"hooksConfig": {"enabled": True}}, f)
        self.assertNotIn("hooksConfig", self.run_install())

    def test_repeat_and_uninstall(self):
        self.run_install()
        os.makedirs(os.path.join(self.target, "skills", "mine"))
        self.run_install("--uninstall")
        self.assertEqual(os.listdir(os.path.join(self.target, "skills")), ["mine"])
        self.assertEqual(os.listdir(os.path.join(self.target, "agents")), [])
        self.assertEqual(self.settings(), {})

    def test_leaves_a_real_folder_alone(self):
        os.makedirs(os.path.join(self.target, "skills", "ariadne"))
        self.assertIn("NOTE", self.run_install())
        self.assertFalse(os.path.islink(os.path.join(self.target, "skills", "ariadne")))


class MemoryInstallCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        subprocess.run(["git", "init", "-q", self.root], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def install(self, *args):
        p = subprocess.run([sys.executable, MEMORY_INSTALL, self.root, *args], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def settings(self):
        with open(os.path.join(self.root, ".gigacode", "settings.json")) as f:
            return json.load(f)

    def test_claude_only_repository_gets_no_gigacode_folder(self):
        self.install()
        self.assertFalse(os.path.exists(os.path.join(self.root, ".gigacode")))
        self.assertFalse(os.path.exists(os.path.join(self.root, ".ariadne", "bin", "gigacode-hook")))

    def test_flag_adds_the_hook_once(self):
        self.assertIn("GigaCode", self.install("--gigacode"))
        self.install("--gigacode")
        hooks = self.settings()["hooks"]
        self.assertEqual([len(hooks[e]) for e in ("PreToolUse", "PostToolUse", "SessionStart")], [1, 1, 1])
        with open(os.path.join(self.root, ".ariadne", "bin", "gigacode-hook")) as f, open(HOOK) as g:
            self.assertEqual(re.sub(r"(#|//) Ariadne-Version: \S+\n", "", f.read(), count=1), g.read())

    def test_gigacode_config_is_detected_and_kept(self):
        os.makedirs(os.path.join(self.root, ".gigacode"))
        with open(os.path.join(self.root, ".gigacode", "settings.json"), "w") as f:
            json.dump({"tools": {"sandbox": False}}, f)
        self.install()
        settings = self.settings()
        self.assertEqual(settings["tools"], {"sandbox": False})
        self.assertIn("gigacode-hook", json.dumps(settings["hooks"]))


if __name__ == "__main__":
    unittest.main()
