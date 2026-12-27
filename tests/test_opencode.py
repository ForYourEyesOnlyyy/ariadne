"""OpenCode support: the plugin in opencode/ariadne.js, its installer, and memory/install --opencode.

The plugin is driven through tests/opencode_driver.mjs, which calls it the way OpenCode 1 and
OpenCode 2 do. Those tests need Node.js and are skipped without it.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from test_area_lint import CLI, INDEX, STORAGE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "opencode", "ariadne.js")
OC_INSTALL = os.path.join(ROOT, "opencode", "install")
MEMORY_INSTALL = os.path.join(ROOT, "memory", "install")
DRIVER = os.path.join(ROOT, "tests", "opencode_driver.mjs")
NODE = shutil.which("node")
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

    def drive(self, calls, api="v2", plugin=PLUGIN, messages=None):
        scenario = {"api": api, "directory": self.root, "calls": calls, "messages": messages or []}
        env = dict(os.environ, ARIADNE_STATE_DIR=self.state, ARIADNE_PYTHON=sys.executable)
        env.pop("CLAUDE_PROJECT_DIR", None)
        p = subprocess.run([NODE, DRIVER, plugin], input=json.dumps(scenario),
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout.strip().splitlines()[-1])


def edit(path, **kw):
    return dict({"hook": "before", "tool": "edit", "input": {"path": path, "oldString": "a", "newString": "b"}}, **kw)


@unittest.skipUnless(NODE, "needs Node.js")
class PluginCase(RepoCase):
    def test_first_edit_in_an_area_is_held_with_its_entries(self):
        out = self.drive([edit("src/storage/json_store.py")])
        self.assertEqual(out["id"], "ariadne")
        held = out["results"][0]["held"]
        self.assertIn("storage-1: One JSON file", held)
        self.assertIn("Dropped because: Interleaved writers", held)
        self.assertNotIn("cli-1:", held)

    def test_retry_passes_and_other_areas_are_held_separately(self):
        out = self.drive([edit("src/storage/json_store.py"), edit("src/storage/json_store.py"), edit("src/cli.py")])
        held = [r["held"] for r in out["results"]]
        self.assertIsNotNone(held[0])
        self.assertIsNone(held[1])
        self.assertIn("cli-1:", held[2])

    def test_an_edit_in_a_worktree_is_held(self):
        g = ["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@t"]
        tree = self.path(".ariadne", "work", "s", "wt", "T1")
        for args in (["add", "-A"], ["commit", "-qm", "init"], ["worktree", "add", "-q", "--detach", tree]):
            subprocess.run(g + args, check=True, capture_output=True)
        out = self.drive([edit(os.path.join(tree, "src/cli.py")),
                          {"hook": "before", "tool": "bash", "sessionID": "s2",
                           "input": {"command": "echo x > src/cli.py", "workdir": tree}}])
        self.assertIn("cli-1:", out["results"][0]["held"])
        self.assertIn("cli-1:", out["results"][1]["held"])

    def test_v1_argument_names_and_hooks(self):
        out = self.drive([
            {"hook": "before", "tool": "write", "input": {"filePath": self.path("src/storage/new.py"), "content": ""}},
            {"hook": "before", "tool": "write", "input": {"filePath": self.path("src/storage/new.py"), "content": ""}},
        ], api="v1")
        self.assertIn("storage-1", out["results"][0]["held"])
        self.assertIsNone(out["results"][1]["held"])

    def test_patch_is_held_for_any_file_it_touches(self):
        patch = "*** Begin Patch\n*** Update File: README.md\n@@\n-a\n+b\n*** Add File: src/cli.py\n+x\n*** End Patch"
        for api, tool in (("v2", "patch"), ("v1", "apply_patch")):
            with self.subTest(api=api):
                out = self.drive([{"hook": "before", "tool": tool, "input": {"patchText": patch},
                                   "sessionID": api}], api=api)
                self.assertIn("cli-1:", out["results"][0]["held"])

    def test_a_shell_command_that_writes_an_area_is_held(self):
        for api in ("v2", "v1"):
            with self.subTest(api=api):
                out = self.drive([
                    {"hook": "before", "tool": "bash", "input": {"command": "cat src/cli.py"}, "sessionID": api},
                    {"hook": "before", "tool": "bash", "input": {"command": "echo x > cli.py", "workdir": "src"},
                     "sessionID": api},
                    {"hook": "before", "tool": "bash", "input": {"command": "echo x > cli.py", "workdir": "src"},
                     "sessionID": api},
                ], api=api)
                held = [r["held"] for r in out["results"]]
                self.assertIsNone(held[0])
                self.assertIn("cli-1:", held[1])
                self.assertIsNone(held[2])

    def test_reading_the_area_file_counts_as_seen(self):
        out = self.drive([
            {"hook": "after", "tool": "read", "input": {"path": self.path("docs/areas/storage.md")}},
            edit("src/storage/json_store.py"),
        ])
        self.assertIsNone(out["results"][1]["held"])

    def test_compaction_shows_entries_again(self):
        for api in ("v2", "v1"):
            with self.subTest(api=api):
                out = self.drive([edit("src/cli.py", sessionID=api), {"hook": "compact", "sessionID": api},
                                  edit("src/cli.py", sessionID=api)], api=api)
                self.assertIsNotNone(out["results"][0]["held"])
                self.assertIsNotNone(out["results"][2]["held"])

    def test_a_broken_record_edit_is_reported_in_the_tool_output(self):
        self.write("docs/areas/cli.md", "# CLI\n\n## In force\n### cli-1: no date\n")
        target = self.path("docs/areas/cli.md")
        out = self.drive([{"hook": "after", "tool": "edit", "input": {"path": target},
                           "result": {"content": [{"type": "text", "text": "edited"}]}}])
        content = out["results"][0]["result"]["content"]
        self.assertEqual(content[0]["text"], "edited")
        self.assertIn("does not pass its checks", content[-1]["text"])
        out = self.drive([{"hook": "after", "tool": "edit", "input": {"filePath": target}, "result": "edited"}], api="v1")
        self.assertTrue(out["results"][0]["result"].startswith("edited"))
        self.assertIn("does not pass its checks", out["results"][0]["result"])

    def test_no_record_means_no_hold(self):
        os.remove(self.path("docs/areas/INDEX.md"))
        out = self.drive([edit("src/storage/json_store.py")])
        self.assertIsNone(out["results"][0]["held"])

    def test_checkout_copy_stands_aside_for_the_repository_copy(self):
        subprocess.run([sys.executable, MEMORY_INSTALL, self.root, "--opencode"], check=True, capture_output=True)
        vendored = self.path(".opencode", "plugins", "ariadne-area-hook.js")
        out = self.drive([edit("src/storage/json_store.py")])
        self.assertIsNone(out["results"][0]["held"])
        out = self.drive([edit("src/storage/json_store.py", sessionID="s2")], plugin=vendored)
        self.assertEqual(out["id"], "ariadne.area-hook")
        self.assertIn("storage-1", out["results"][0]["held"])

    def test_repository_copy_does_nothing_without_the_vendored_hook(self):
        os.makedirs(self.path(".opencode", "plugins"))
        vendored = self.path(".opencode", "plugins", "ariadne-area-hook.js")
        shutil.copy(PLUGIN, vendored)
        out = self.drive([edit("src/storage/json_store.py")], plugin=vendored)
        self.assertFalse(out["loaded"])

    def events(self, slug):
        path = self.path(".ariadne", "work", slug, "events.jsonl")
        deadline = time.time() + 10
        while time.time() < deadline:
            if os.path.exists(path):
                with open(path) as f:
                    lines = [json.loads(l) for l in f if l.strip()]
                if any(e["event"] == "reply" for e in lines):
                    return lines
            time.sleep(0.1)
        with open(path) as f:
            return [json.loads(l) for l in f if l.strip()]

    def test_subagent_dispatch_and_background_reply_are_logged(self):
        self.write(".ariadne/work/rate/ledger.md", "")
        prompt = "{}\nnote: {}\ntask: T2".format(EXECUTOR, self.path(".ariadne/work/rate/note.md"))
        call = {"tool": "subagent", "input": {"agent": "ariadne-executor", "description": "T2", "prompt": prompt},
                "id": "call-7"}
        reply = [{"type": "user", "text": prompt},
                 {"type": "assistant", "content": [{"type": "text", "text": "DONE\nreport: x"}]}]
        self.drive([dict(call, hook="before"),
                    dict(call, hook="after", result={"output": {"sessionID": "child", "status": "running",
                                                                "output": ""}})], messages=reply)
        events = self.events("rate")
        self.assertEqual([e["event"] for e in events], ["dispatch", "reply"])
        self.assertEqual(events[0]["role"], "executor")
        self.assertEqual(events[0]["task"], "T2")
        self.assertEqual(events[1]["status"], "DONE")
        self.assertEqual(events[1]["id"], "call-7")

    def steps(self, slug):
        path = self.path(".ariadne", "work", slug, "ledger.md")
        deadline = time.time() + 10
        while time.time() < deadline:
            with open(path) as f:
                found = [l.split()[1] for l in f if l.startswith("step:")]
            if len(found) > 1:
                return found
            time.sleep(0.1)
        return found

    def test_an_edit_after_the_brief_moves_a_quick_run_on(self):
        self.write(".ariadne/work/q/ledger.md", "mode: quick\nstep: brief (2026-12-04T10:00:00Z)\n")
        self.drive([dict(edit("src/cli.py"), hook="after")])
        self.assertEqual(self.steps("q"), ["brief", "build"])

    def test_v1_task_reply_is_logged(self):
        self.write(".ariadne/work/rate/ledger.md", "")
        prompt = "{}\ntask: T1".format(EXECUTOR)
        call = {"tool": "task", "input": {"subagent_type": "ariadne-executor", "description": "T1", "prompt": prompt}}
        self.drive([dict(call, hook="before"), dict(call, hook="after", result="BLOCKED\nthe note is wrong")],
                   api="v1")
        events = self.events("rate")
        self.assertEqual([e["event"] for e in events], ["dispatch", "reply"])
        self.assertEqual(events[1]["status"], "BLOCKED")


class OpenCodeInstallCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.target = os.path.join(self.tmp.name, "opencode")

    def tearDown(self):
        self.tmp.cleanup()

    def run_install(self, *args):
        p = subprocess.run([sys.executable, OC_INSTALL, "--config-dir", self.target, *args],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def read(self, *parts):
        with open(os.path.join(self.target, *parts)) as f:
            return f.read()

    def test_installs_skills_agents_and_plugin(self):
        self.run_install()
        for name in ("ariadne", "ariadne-onboard"):
            link = os.path.join(self.target, "skills", name)
            self.assertTrue(os.path.islink(link))
            self.assertTrue(os.path.exists(os.path.join(link, "SKILL.md")))
        for role in ("scout", "executor", "checker", "verifier", "reviewer"):
            agent = self.read("agents", "ariadne-{}.md".format(role))
            self.assertIn("mode: subagent", agent)
            self.assertNotIn("model:", agent)
            self.assertIn("first line of your instructions", agent)
        self.assertIn(PLUGIN.replace(os.sep, "/"), self.read("plugins", "ariadne.js"))

    def test_read_only_roles_cannot_edit(self):
        self.run_install()
        self.assertIn("edit: deny", self.read("agents", "ariadne-verifier.md"))
        self.assertIn("edit: deny", self.read("agents", "ariadne-scout.md"))
        self.assertNotIn("edit: deny", self.read("agents", "ariadne-executor.md"))

    def test_models_by_tier(self):
        self.run_install("--cheap", "anthropic/claude-haiku-5-5", "--mid", "anthropic/claude-sonnet-5-5")
        self.assertIn("model: anthropic/claude-haiku-5-5", self.read("agents", "ariadne-scout.md"))
        self.assertIn("model: anthropic/claude-sonnet-5-5", self.read("agents", "ariadne-checker.md"))
        self.assertNotIn("model:", self.read("agents", "ariadne-reviewer.md"))

    def test_model_must_name_a_provider(self):
        p = subprocess.run([sys.executable, OC_INSTALL, "--config-dir", self.target, "--cheap", "haiku"],
                           capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)

    def test_repeat_and_uninstall(self):
        self.run_install()
        self.run_install()
        os.makedirs(os.path.join(self.target, "skills", "mine"))
        self.run_install("--uninstall")
        self.assertEqual(os.listdir(os.path.join(self.target, "skills")), ["mine"])
        self.assertEqual(os.listdir(os.path.join(self.target, "agents")), [])
        self.assertFalse(os.path.exists(os.path.join(self.target, "plugins", "ariadne.js")))

    def test_leaves_a_real_folder_alone(self):
        os.makedirs(os.path.join(self.target, "skills", "ariadne"))
        out = self.run_install()
        self.assertIn("NOTE", out)
        self.assertFalse(os.path.islink(os.path.join(self.target, "skills", "ariadne")))

    @unittest.skipUnless(NODE, "needs Node.js")
    def test_installed_plugin_loads_from_the_checkout(self):
        self.run_install()
        script = "import(process.argv[1]).then(m => console.log(m.default.id))"
        from pathlib import Path
        url = Path(self.target, "plugins", "ariadne.js").as_uri()
        p = subprocess.run([NODE, "-e", script, url], capture_output=True, text=True)
        self.assertEqual(p.stdout.strip(), "ariadne", p.stderr)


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

    def vendored(self):
        return os.path.join(self.root, ".opencode", "plugins", "ariadne-area-hook.js")

    def test_claude_only_repository_gets_no_opencode_folder(self):
        self.install()
        self.assertFalse(os.path.exists(os.path.join(self.root, ".opencode")))

    def test_flag_adds_the_plugin(self):
        out = self.install("--opencode")
        self.assertIn("OpenCode", out)
        with open(self.vendored()) as f, open(PLUGIN) as g:
            self.assertEqual(re.sub(r"(#|//) Ariadne-Version: \S+\n", "", f.read(), count=1), g.read())

    def test_opencode_config_is_detected(self):
        with open(os.path.join(self.root, "opencode.json"), "w") as f:
            f.write("{}\n")
        self.install()
        self.assertTrue(os.path.exists(self.vendored()))


class PluginFileCase(unittest.TestCase):
    def test_only_a_default_export(self):
        # OpenCode 1 may call every exported function as a plugin.
        with open(PLUGIN) as f:
            exports = [l for l in f if l.startswith("export")]
        self.assertEqual(exports, ["export default {\n"])


if __name__ == "__main__":
    unittest.main()
