"""Codex support: the hook adapter in codex/hook, its installer, and memory/install --codex.

The adapter is fed the events Codex CLI sends (Claude Code's hook format, with Codex's
tools: apply_patch, Bash, spawn_agent), the way Codex runs a command hook: JSON on stdin,
the session folder as cwd.
"""

import json
import os
import subprocess
import sys
import tempfile
try:
    import tomllib
except ImportError:  # Python before 3.11; only the role-file checks need it
    tomllib = None
import unittest

from test_area_lint import CLI, INDEX, STORAGE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "codex", "hook")
CODEX_INSTALL = os.path.join(ROOT, "codex", "install")
MEMORY_INSTALL = os.path.join(ROOT, "memory", "install")
EXECUTOR = os.path.join(ROOT, "skills", "ariadne", "prompts", "executor.md")
VERIFIER = os.path.join(ROOT, "skills", "ariadne", "prompts", "verifier.md")


def patch(*sections):
    return "*** Begin Patch\n" + "".join(sections) + "*** End Patch\n"


def update(path, old="", new="x"):
    return "*** Update File: {}\n@@\n-{}\n+{}\n".format(path, old, new)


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
        return dict(os.environ, ARIADNE_STATE_DIR=self.state, CLAUDE_PROJECT_DIR="/nonexistent")

    def fire(self, event, kind="area", hook=HOOK, cwd=None):
        event = dict({"session_id": "s1", "turn_id": "t1", "cwd": cwd or self.root}, **event)
        p = subprocess.run([sys.executable, hook, kind], input=json.dumps(event), capture_output=True,
                           text=True, cwd=cwd or self.root, env=self.env(), timeout=60)
        return p.returncode, p.stdout, p.stderr

    def before_patch(self, text, cwd=None):
        return self.fire({"hook_event_name": "PreToolUse", "tool_name": "apply_patch",
                          "tool_use_id": "c1", "tool_input": {"command": text}}, cwd=cwd)

    def after_patch(self, text):
        return self.fire({"hook_event_name": "PostToolUse", "tool_name": "apply_patch", "tool_use_id": "c1",
                          "tool_input": {"command": text}, "tool_response": "Success."})

    def after_shell(self, command, cwd=None):
        return self.fire({"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_use_id": "c2",
                          "tool_input": {"command": command}, "tool_response": "..."}, cwd=cwd)


class HookCase(RepoCase):
    def test_first_patch_in_an_area_is_held_with_its_entries(self):
        code, _, err = self.before_patch(patch(update("src/storage/json_store.py")))
        self.assertEqual(code, 2)
        self.assertIn("storage-1: One JSON file", err)
        self.assertNotIn("cli-1:", err)

    def test_retry_passes_and_other_areas_are_held_separately(self):
        text = patch(update("src/storage/json_store.py"))
        self.assertEqual(self.before_patch(text)[0], 2)
        self.assertEqual(self.before_patch(text)[0], 0)
        code, _, err = self.before_patch(patch("*** Add File: src/cli.py\n+x\n"))
        self.assertEqual(code, 2)
        self.assertIn("cli-1:", err)

    def test_a_patch_over_two_areas_shows_both(self):
        code, _, err = self.before_patch(patch(update("src/storage/json_store.py"), update(self.path("src/cli.py"))))
        self.assertEqual(code, 2)
        self.assertIn("storage-1:", err)
        self.assertIn("cli-1:", err)

    def test_paths_are_relative_to_the_tool_folder(self):
        code, _, err = self.before_patch(patch(update("cli.py")), cwd=self.path("src"))
        self.assertEqual(code, 2)
        self.assertIn("cli-1:", err)

    def test_reading_the_area_file_with_the_shell_counts_as_seen(self):
        for command in ("cat docs/areas/storage.md", "sed -n '1,80p' docs/areas/storage.md",
                        "bash -lc 'cat docs/areas/storage.md'"):
            with self.subTest(command=command):
                self.state = os.path.join(self.root, "state-" + str(abs(hash(command))))
                code, out, _ = self.after_shell(command)
                self.assertEqual((code, out), (0, ""))
                self.assertEqual(self.before_patch(patch(update("src/storage/json_store.py")))[0], 0)

    def test_reading_from_a_subfolder_counts_as_seen(self):
        self.after_shell("cat ../docs/areas/cli.md", cwd=self.path("src"))
        self.assertEqual(self.before_patch(patch(update("src/cli.py")))[0], 0)

    def test_other_shell_commands_do_nothing(self):
        self.assertEqual(self.after_shell("ls docs/areas"), (0, "", ""))
        self.assertEqual(self.before_patch(patch(update("src/cli.py")))[0], 2)

    def test_compaction_shows_entries_again(self):
        text = patch(update("src/cli.py"))
        self.assertEqual(self.before_patch(text)[0], 2)
        self.fire({"hook_event_name": "SessionStart", "source": "compact"})
        self.assertEqual(self.before_patch(text)[0], 2)

    def test_subagents_keep_their_own_seen_list(self):
        text = patch(update("src/cli.py"))
        self.assertEqual(self.before_patch(text)[0], 2)
        code, _, _ = self.fire({"hook_event_name": "PreToolUse", "tool_name": "apply_patch", "agent_id": "a1",
                                "agent_type": "ariadne-executor", "tool_input": {"command": text}})
        self.assertEqual(code, 2)

    def test_a_broken_record_edit_is_reported_as_context_not_as_a_failure(self):
        self.write("docs/areas/cli.md", "# CLI\n\n## In force\n### cli-1: no date\n")
        code, out, _ = self.after_patch(patch(update("docs/areas/cli.md")))
        self.assertEqual(code, 0)
        result = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(result["hookEventName"], "PostToolUse")
        self.assertIn("does not pass its checks", result["additionalContext"])

    def test_no_record_means_no_hold(self):
        os.remove(self.path("docs/areas/INDEX.md"))
        self.assertEqual(self.before_patch(patch(update("src/cli.py")))[0], 0)

    def test_other_tools_pass(self):
        code, _, _ = self.fire({"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                "tool_input": {"command": "rm -rf src"}})
        self.assertEqual(code, 0)

    def test_an_edit_in_a_worktree_is_held(self):
        g = ["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@t"]
        tree = self.path(".ariadne", "work", "s", "wt", "T1")
        for args in (["add", "-A"], ["commit", "-qm", "init"], ["worktree", "add", "-q", "--detach", tree]):
            subprocess.run(g + args, check=True, capture_output=True)
        code, _, err = self.before_patch(patch(update(os.path.join(tree, "src/cli.py"))))
        self.assertEqual(code, 2)
        self.assertIn("cli-1:", err)

    def test_checkout_copy_stays_when_the_repository_copy_has_no_script(self):
        subprocess.run([sys.executable, MEMORY_INSTALL, self.root, "--codex"], check=True, capture_output=True)
        os.remove(self.path(".ariadne", "bin", "codex-hook"))
        self.assertEqual(self.before_patch(patch(update("src/cli.py")))[0], 2)

    def test_checkout_copy_stands_aside_for_the_repository_copy(self):
        subprocess.run([sys.executable, MEMORY_INSTALL, self.root, "--codex"], check=True, capture_output=True)
        text = patch(update("src/cli.py"))
        self.assertEqual(self.before_patch(text)[0], 0)
        vendored = self.path(".ariadne", "bin", "codex-hook")
        code, _, err = self.fire({"hook_event_name": "PreToolUse", "tool_name": "apply_patch", "session_id": "s2",
                                  "tool_input": {"command": text}}, hook=vendored)
        self.assertEqual(code, 2)
        self.assertIn("cli-1:", err)

    def test_registered_repository_command_runs_from_a_subfolder(self):
        subprocess.run([sys.executable, MEMORY_INSTALL, self.root, "--codex"], check=True, capture_output=True)
        with open(self.path(".codex", "hooks.json")) as f:
            command = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        event = {"session_id": "s3", "cwd": self.path("src"), "hook_event_name": "PreToolUse",
                 "tool_name": "apply_patch", "tool_input": {"command": patch(update("cli.py"))}}
        p = subprocess.run(["sh", "-c", command], input=json.dumps(event), capture_output=True, text=True,
                           cwd=self.path("src"), env=self.env(), timeout=60)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("cli-1:", p.stderr)


class ProgressCase(RepoCase):
    def setUp(self):
        super().setUp()
        self.write(".ariadne/work/rate/ledger.md", "")

    def events(self):
        with open(self.path(".ariadne", "work", "rate", "events.jsonl")) as f:
            return [json.loads(l) for l in f if l.strip()]

    def spawn(self, call_id, prompt, agent_type="ariadne-executor"):
        self.fire({"hook_event_name": "PreToolUse", "tool_name": "spawn_agent", "tool_use_id": call_id,
                   "tool_input": {"message": prompt, "agent_type": agent_type}}, kind="progress")

    def stop(self, agent_id, reply, agent_type="ariadne-executor", transcript=None):
        event = {"hook_event_name": "SubagentStop", "session_id": "child", "agent_id": agent_id,
                 "agent_type": agent_type, "last_assistant_message": reply, "stop_hook_active": False,
                 "agent_transcript_path": transcript}
        self.fire(event, kind="progress")

    def test_a_patch_after_the_brief_moves_a_quick_run_on(self):
        self.write(".ariadne/work/q/ledger.md", "mode: quick\nstep: brief (2026-12-04T10:00:00Z)\n")
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "apply_patch", "tool_use_id": "c1",
                   "tool_input": {"command": update("src/cli.py")}, "tool_response": "Success."}, kind="progress")
        with open(self.path(".ariadne/work/q/ledger.md")) as f:
            self.assertEqual([l.split()[1] for l in f if l.startswith("step:")], ["brief", "build"])

    def test_dispatch_and_reply_are_logged(self):
        self.spawn("call-7", "{}\nnote: {}\ntask: T2".format(EXECUTOR, self.path(".ariadne/work/rate/note.md")))
        self.assertEqual([e["event"] for e in self.events()], ["dispatch"])
        self.stop("019a-thread", "DONE\nreport: x")
        events = self.events()
        self.assertEqual([e["event"] for e in events], ["dispatch", "reply"])
        self.assertEqual(events[0]["role"], "executor")
        self.assertEqual(events[0]["task"], "T2")
        self.assertEqual(events[1]["id"], "call-7")
        self.assertEqual(events[1]["task"], "T2")
        self.assertEqual(events[1]["status"], "DONE")
        self.assertEqual(events[1]["agent"], "019a-thread")

    def test_parallel_agents_are_matched_by_their_transcript(self):
        first = "{}\ntask: T1".format(EXECUTOR)
        second = "{}\ntask: T2".format(EXECUTOR)
        self.spawn("call-1", first)
        self.spawn("call-2", second)
        transcript = self.path("t2.jsonl")
        with open(transcript, "w") as f:
            f.write(json.dumps({"type": "response_item", "payload": {"role": "user", "content": [
                {"type": "input_text", "text": second}]}}) + "\n")
        self.stop("agent-b", "BLOCKED\nwhy", transcript=transcript)
        self.stop("agent-a", "DONE")
        replies = [e for e in self.events() if e["event"] == "reply"]
        self.assertEqual([(r["id"], r["task"], r["status"]) for r in replies],
                         [("call-2", "T2", "BLOCKED"), ("call-1", "T1", "DONE")])

    def test_reviewer_counts_are_logged(self):
        self.spawn("call-3", "{}\nwave: 1".format(VERIFIER), agent_type="ariadne-verifier")
        self.stop("v1", "BLOCKER 1, WARNING 0, INFO 2\nx", agent_type="ariadne-verifier")
        reply = self.events()[-1]
        self.assertEqual((reply["role"], reply["blocker"], reply["info"]), ("verifier", 1, 2))

    def test_other_agents_are_ignored(self):
        self.spawn("call-4", "Find where dates are parsed", agent_type="explorer")
        self.stop("x1", "found it", agent_type="explorer")
        self.assertFalse(os.path.exists(self.path(".ariadne", "work", "rate", "events.jsonl")))

    def test_a_stop_with_nothing_pending_does_nothing(self):
        self.stop("x2", "DONE")
        self.assertFalse(os.path.exists(self.path(".ariadne", "work", "rate", "events.jsonl")))


class InstallCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.target = os.path.join(self.tmp.name, "codex")

    def tearDown(self):
        self.tmp.cleanup()

    def run_install(self, *args):
        p = subprocess.run([sys.executable, CODEX_INSTALL, "--config-dir", self.target, *args],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def read(self, *parts):
        with open(os.path.join(self.target, *parts)) as f:
            return f.read()

    def agent(self, role):
        if tomllib is None:
            self.skipTest("needs Python 3.11 or later to read TOML")
        return tomllib.loads(self.read("agents", "ariadne-{}.toml".format(role)))

    def hooks(self):
        return json.loads(self.read("hooks.json"))

    def test_installs_skills_agents_and_hooks(self):
        out = self.run_install()
        self.assertIn("/hooks", out)
        for name in ("ariadne", "ariadne-onboard"):
            link = os.path.join(self.target, "skills", name)
            self.assertTrue(os.path.islink(link))
            self.assertTrue(os.path.exists(os.path.join(link, "SKILL.md")))
        for role in ("scout", "executor", "checker", "verifier", "reviewer"):
            agent = self.agent(role)
            self.assertEqual(agent["name"], "ariadne-" + role)
            self.assertIn("Dispatched by the ariadne skill", agent["description"])
            self.assertIn("first line of your instructions", agent["developer_instructions"])
            self.assertNotIn("model", agent)
        hooks = self.hooks()["hooks"]
        self.assertEqual(sorted(hooks), ["PostToolUse", "PreToolUse", "SessionStart", "SubagentStop"])
        self.assertIn(HOOK, hooks["PreToolUse"][0]["hooks"][0]["command"])
        self.assertEqual(hooks["PreToolUse"][0]["matcher"], "apply_patch")
        self.assertEqual(hooks["PreToolUse"][1]["matcher"], "spawn_agent")

    def test_roles_set_no_sandbox(self):
        # Codex ignores sandbox_mode in a role file, so writing one would only mislead.
        self.run_install()
        for role in ("scout", "executor", "checker", "verifier", "reviewer"):
            self.assertNotIn("sandbox_mode", self.agent(role))

    def test_models_by_tier(self):
        self.run_install("--cheap", "gpt-mini", "--mid", "gpt-mid")
        self.assertEqual(self.agent("scout")["model"], "gpt-mini")
        self.assertEqual(self.agent("checker")["model"], "gpt-mid")
        self.assertNotIn("model", self.agent("reviewer"))

    def test_codex_home_is_the_default(self):
        home = os.path.join(self.tmp.name, "home")
        p = subprocess.run([sys.executable, CODEX_INSTALL], capture_output=True, text=True,
                           env=dict(os.environ, CODEX_HOME=home))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.exists(os.path.join(home, "agents", "ariadne-scout.toml")))

    def test_keeps_other_hooks(self):
        os.makedirs(self.target)
        theirs = {"matcher": "Bash", "hooks": [{"type": "command", "command": "audit"}]}
        with open(os.path.join(self.target, "hooks.json"), "w") as f:
            json.dump({"description": "mine", "hooks": {"PreToolUse": [theirs]}}, f)
        self.run_install()
        self.run_install()
        data = self.hooks()
        self.assertEqual(data["description"], "mine")
        self.assertEqual(len(data["hooks"]["PreToolUse"]), 3)
        self.assertEqual(data["hooks"]["PreToolUse"][0], theirs)
        self.run_install("--uninstall")
        self.assertEqual(self.hooks(), {"description": "mine", "hooks": {"PreToolUse": [theirs]}})

    def test_hooks_that_are_not_plain_json_are_left_alone(self):
        os.makedirs(self.target)
        text = '{\n  // mine\n}\n'
        with open(os.path.join(self.target, "hooks.json"), "w") as f:
            f.write(text)
        self.assertIn("ACTION", self.run_install())
        self.assertEqual(self.read("hooks.json"), text)

    def test_repeat_and_uninstall(self):
        self.run_install()
        os.makedirs(os.path.join(self.target, "skills", "mine"))
        self.run_install("--uninstall")
        self.assertEqual(os.listdir(os.path.join(self.target, "skills")), ["mine"])
        self.assertEqual(os.listdir(os.path.join(self.target, "agents")), [])
        self.assertFalse(os.path.exists(os.path.join(self.target, "hooks.json")))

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

    def hooks(self):
        with open(os.path.join(self.root, ".codex", "hooks.json")) as f:
            return json.load(f)

    def test_claude_only_repository_gets_no_codex_folder(self):
        self.install()
        self.assertFalse(os.path.exists(os.path.join(self.root, ".codex")))
        self.assertFalse(os.path.exists(os.path.join(self.root, ".ariadne", "bin", "codex-hook")))

    def test_codex_flag_vendors_and_registers_the_hook(self):
        out = self.install("--codex")
        self.assertIn("/hooks", out)
        self.assertTrue(os.path.exists(os.path.join(self.root, ".ariadne", "bin", "codex-hook")))
        hooks = self.hooks()["hooks"]
        self.assertEqual(hooks["PreToolUse"][0]["matcher"], "apply_patch")
        self.assertIn(".ariadne/bin/codex-hook", hooks["PreToolUse"][0]["hooks"][0]["command"])

    def test_existing_codex_folder_is_detected_and_kept(self):
        os.makedirs(os.path.join(self.root, ".codex"))
        with open(os.path.join(self.root, ".codex", "hooks.json"), "w") as f:
            json.dump({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "x"}]}]}}, f)
        self.install()
        self.install()
        hooks = self.hooks()["hooks"]
        self.assertEqual(len(hooks["Stop"]), 1)
        self.assertEqual(len(hooks["PreToolUse"]), 1)


if __name__ == "__main__":
    unittest.main()
