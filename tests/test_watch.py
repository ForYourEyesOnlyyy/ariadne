"""The progress page: the dispatch hook, the run folder commands, the derived state and the server."""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import unittest.mock
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "ariadne", "scripts")
PROMPTS = os.path.join(ROOT, "skills", "ariadne", "prompts")
HOOK = os.path.join(SCRIPTS, "progress-hook")
WATCH = os.path.join(SCRIPTS, "watch")


def load(path, name):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


watch = load(WATCH, "ariadne_watch")
hook = load(HOOK, "ariadne_progress_hook")

NOTE = """# Rate limiting

## Tasks

Waves: 1 (T1, T2), 2 (T3, design-review: yes)

### T1: Token bucket store   wave: 1   risk: risky   covers: D-1, A-1
Files: src/bucket.py
### T2: Config loading   wave: 1   risk: normal   covers: D-2
### T3: Middleware   wave: 2   risk: normal   covers: A-2
"""


class RunCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def cli(self, *args):
        return subprocess.run([sys.executable, WATCH, "--repo", self.root] + list(args),
                              capture_output=True, text=True)

    def open_run(self, slug="rate", mode="full", notes="off"):
        """A run; its note stays in the run folder unless `notes` is None (the default, committed)."""
        os.makedirs(self.path(".ariadne"), exist_ok=True)
        with open(self.path(".ariadne", "config.yaml"), "w") as f:
            f.write("watch: off\n" + ("notes: {}\n".format(notes) if notes else ""))
        p = self.cli("start", slug, "--mode", mode, "--request", "Add rate limiting")
        self.assertEqual(p.returncode, 0, p.stderr)
        return self.path(".ariadne", "work", slug)

    def dispatch(self, role, lines, reply=None, use_id=True):
        self.n += 1
        prompt = "\n".join([os.path.join(PROMPTS, role + ".md")] + lines)
        event = {"tool_name": "Agent", "cwd": self.root, "tool_input": {"prompt": prompt}}
        if use_id:
            event["tool_use_id"] = "call{}".format(self.n)
        self.run_hook(dict(event, hook_event_name="PreToolUse"))
        if reply is not None:
            self.run_hook(dict(event, hook_event_name="PostToolUse",
                               tool_response={"content": [{"type": "text", "text": reply}]}))

    def run_hook(self, event):
        p = subprocess.run([sys.executable, HOOK], input=json.dumps(event), capture_output=True, text=True,
                           env=dict(os.environ, CLAUDE_PROJECT_DIR=self.root))
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "")

    def events(self, slug="rate"):
        with open(self.path(".ariadne", "work", slug, "events.jsonl")) as f:
            return [json.loads(l) for l in f]

    def run_state(self, slug="rate"):
        return next(r for r in watch.state(self.root)["runs"] if r["slug"] == slug)


class HookTest(RunCase):
    def test_a_role_dispatch_and_its_reply_are_logged_in_the_run_folder(self):
        folder = self.open_run()
        self.dispatch("executor", ["note: {}/note.md".format(folder), "task: T1",
                                   "report: {}/T1-report.md".format(folder)], reply="DONE_WITH_CONCERNS\nsee report")
        events = self.events()
        self.assertEqual([e["event"] for e in events], ["dispatch", "reply"])
        self.assertEqual(events[0]["role"], "executor")
        self.assertEqual(events[0]["task"], "T1")
        self.assertEqual(events[1]["status"], "DONE_WITH_CONCERNS")
        self.assertEqual(events[0]["id"], events[1]["id"])

    def test_finding_counts_and_the_wave_of_a_fix_are_read(self):
        folder = self.open_run()
        self.dispatch("verifier", ["note: {}/note.md   wave: 1   package: {}/wave1.diff".format(folder, folder)],
                      reply="BLOCKER 1, WARNING 2, INFO 3\nB: A-1 not met")
        self.dispatch("executor", ["note: {}/note.md   findings: {}/wave1-findings.md".format(folder, folder)])
        reply = self.events()[1]
        self.assertEqual((reply["blocker"], reply["warning"], reply["info"]), (1, 2, 3))
        fix = self.events()[2]
        self.assertTrue(fix["fix"])
        self.assertEqual(fix["wave"], "1")

    def test_a_dispatch_without_a_run_path_goes_to_the_latest_run(self):
        self.open_run("older")
        os.utime(self.path(".ariadne", "work", "older", "ledger.md"), (1, 1))
        self.open_run("newer")
        self.dispatch("scout", ["question: where is auth", "paths: src/"])
        self.assertEqual(self.events("newer")[0]["role"], "scout")
        self.assertFalse(os.path.exists(self.path(".ariadne", "work", "older", "events.jsonl")))

    def test_other_dispatches_and_bad_input_are_ignored_silently(self):
        folder = self.open_run()
        self.run_hook({"tool_name": "Agent", "hook_event_name": "PreToolUse", "cwd": self.root,
                       "tool_input": {"prompt": "Find the flaky test"}})
        self.run_hook({"tool_name": "Bash", "hook_event_name": "PreToolUse", "cwd": self.root,
                       "tool_input": {"command": os.path.join(PROMPTS, "executor.md")}})
        p = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
        self.assertFalse(os.path.exists(os.path.join(folder, "events.jsonl")))

    def launch(self, role, lines, agent):
        """A dispatch that Claude Code runs in the background: the Agent call returns at once."""
        self.n += 1
        prompt = "\n".join([os.path.join(PROMPTS, role + ".md")] + lines)
        event = {"tool_name": "Agent", "cwd": self.root, "tool_input": {"prompt": prompt},
                 "tool_use_id": "call{}".format(self.n)}
        self.run_hook(dict(event, hook_event_name="PreToolUse"))
        self.run_hook(dict(event, hook_event_name="PostToolUse",
                           tool_response={"status": "async_launched", "agentId": agent,
                                          "description": "T", "prompt": prompt,
                                          "outputFile": "/tmp/out"}))

    def stop(self, agent, message):
        self.run_hook({"hook_event_name": "SubagentStop", "cwd": self.root, "stop_hook_active": False,
                       "agent_id": agent, "agent_type": "ariadne:ariadne-executor",
                       "last_assistant_message": message})

    def hand_back(self, agent, message):
        self.run_hook({"hook_event_name": "PostToolUse", "cwd": self.root, "tool_name": "SubagentHandback",
                       "agent_id": agent, "tool_input": {"message": message}})

    def test_a_background_agent_is_running_until_it_stops(self):
        folder = self.open_run()
        with open(os.path.join(folder, "note.md"), "w") as f:
            f.write(NOTE)
        note = "note: {}/note.md".format(folder)
        self.launch("executor", [note, "task: T1"], "a1")
        self.launch("executor", [note, "task: T2"], "a2")
        self.assertEqual([e["event"] for e in self.events()], ["dispatch", "launch", "dispatch", "launch"])
        w1 = self.run_state()["waves"][0]
        self.assertEqual([t["status"] for t in w1["tasks"]], ["running", "running"])
        self.assertEqual([t["end"] for t in w1["tasks"]], [None, None])
        self.assertEqual(len(self.run_state()["running"]), 2)

        self.stop("agent-a2", "DONE_WITH_CONCERNS\nsee report")
        reply = self.events()[-1]
        self.assertEqual((reply["event"], reply["id"], reply["role"], reply["task"], reply["status"]),
                         ("reply", "call2", "executor", "T2", "DONE_WITH_CONCERNS"))
        w1 = self.run_state()["waves"][0]
        self.assertEqual([t["status"] for t in w1["tasks"]], ["running", "concerns"])
        self.assertIsNotNone(w1["tasks"][1]["end"])

        self.stop("a2", "DONE")
        self.stop("a1", "DONE")
        self.assertEqual([e["event"] for e in self.events()].count("reply"), 2)
        self.assertEqual([t["status"] for t in self.run_state()["waves"][0]["tasks"]], ["done", "concerns"])
        self.assertEqual(self.run_state()["running"], [])

    def test_a_stop_for_an_agent_the_run_did_not_launch_is_ignored(self):
        folder = self.open_run()
        self.dispatch("scout", ["question: where is auth"], reply="DONE")
        before = self.events()
        self.stop("someone-else", "DONE")
        self.hand_back("someone-else", "BLOCKED")
        self.assertEqual(len(self.events()), len(before) + 1)
        self.assertEqual(self.events()[-1]["event"], "handback")
        self.assertEqual(len(self.run_state()["agents"]), 1)

    def test_a_handed_back_report_gives_the_status_of_a_background_agent(self):
        folder = self.open_run()
        note = "note: {}/note.md".format(folder)
        self.launch("verifier", [note, "wave: 1"], "v1")
        self.hand_back("v1", "BLOCKER 1, WARNING 2, INFO 0\nB: A-1 not met")
        self.stop("v1", "Report handed back.")
        reply = self.events()[-1]
        self.assertEqual((reply["event"], reply["blocker"], reply["warning"]), ("reply", 1, 2))

    def test_a_handed_back_report_gives_the_status_of_a_foreground_agent(self):
        folder = self.open_run()
        self.open_run("other")
        os.utime(os.path.join(folder, "ledger.md"), (1, 1))
        note = "note: {}/note.md".format(folder)
        self.n += 1
        prompt = "\n".join([os.path.join(PROMPTS, "executor.md"), note, "task: T1"])
        event = {"tool_name": "Agent", "cwd": self.root, "tool_input": {"prompt": prompt}, "tool_use_id": "fg"}
        self.run_hook(dict(event, hook_event_name="PreToolUse"))
        self.hand_back("f1", "BLOCKED\nReport: `{}/T1-report.md`".format(folder))
        self.run_hook(dict(event, hook_event_name="PostToolUse",
                           tool_response={"status": "completed", "agentId": "f1",
                                          "content": [{"type": "text", "text": "Report handed back."}]}))
        reply = self.events()[-1]
        self.assertEqual((reply["event"], reply["id"], reply["status"]), ("reply", "fg", "BLOCKED"))
        self.assertFalse(os.path.exists(self.path(".ariadne", "work", "other", "events.jsonl")))

    def test_reply_text_is_found_in_any_result_shape(self):
        self.assertEqual(hook.reply_text("DONE"), "DONE")
        self.assertEqual(hook.reply_text([{"type": "text", "text": "DONE"}]), "DONE")
        self.assertEqual(hook.reply_text({"content": [{"text": "a"}, {"text": "b"}]}), "a\nb")


class CommandTest(RunCase):
    def test_start_writes_the_ledger_and_the_ignore_file_once(self):
        folder = self.open_run()
        ledger = watch.parse_ledger(watch.read_lines(os.path.join(folder, "ledger.md")))
        self.assertEqual((ledger["mode"], ledger["request"]), ("full", "Add rate limiting"))
        self.assertIn("work/", watch.read_lines(self.path(".ariadne", ".gitignore")))
        self.cli("start", "rate", "--mode", "full", "--request", "something else")
        self.assertEqual(watch.read_lines(os.path.join(folder, "ledger.md")).count("mode: full"), 1)

    def test_watch_off_starts_no_page(self):
        self.open_run("x", "quick")
        self.assertFalse(os.path.exists(watch.info_path(self.root)))

    def test_step_appends_a_timestamped_line(self):
        folder = self.open_run()
        self.assertEqual(self.cli("step", "rate", "clarify").returncode, 0)
        last = watch.read_lines(os.path.join(folder, "ledger.md"))[-1]
        self.assertRegex(last, r"^step: clarify \(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ\)$")

    def test_a_full_run_names_its_note_under_docs_changes(self):
        self.open_run("rate", "full", notes=None)
        led = watch.parse_ledger(watch.read_lines(self.path(".ariadne", "work", "rate", "ledger.md")))
        self.assertRegex(led["note"], r"^docs/changes/\d{4}-\d\d-\d\d-rate\.md$")
        p = self.cli("start", "rate", "--mode", "full")
        self.assertIn("Note: " + self.path(led["note"]), p.stdout)
        lines = watch.read_lines(self.path(".ariadne", "work", "rate", "ledger.md"))
        self.assertEqual(sum(l.startswith("note:") for l in lines), 1)

    def test_notes_off_and_a_changes_folder_set_where_the_note_goes(self):
        self.open_run("rate", "full", notes="off")
        led = watch.parse_ledger(watch.read_lines(self.path(".ariadne", "work", "rate", "ledger.md")))
        self.assertEqual(led["note"], os.path.join(".ariadne", "work", "rate", "note.md"))
        self.open_run("other", "full", notes=None)
        with open(self.path(".ariadne", "config.yaml"), "a") as f:
            f.write("changes: design/changes\n")
        self.cli("start", "third", "--mode", "full")
        led = watch.parse_ledger(watch.read_lines(self.path(".ariadne", "work", "third", "ledger.md")))
        self.assertTrue(led["note"].startswith("design/changes/"))

    def test_a_quick_run_names_no_note_until_it_turns_full(self):
        self.open_run("grow", "quick", notes=None)
        self.assertNotIn("note", watch.parse_ledger(watch.read_lines(self.path(".ariadne", "work", "grow", "ledger.md"))))
        self.assertIn("Note: ", self.cli("start", "grow", "--mode", "full").stdout)

    def test_step_on_an_unknown_run_and_a_bad_slug_fail(self):
        self.assertNotEqual(self.cli("step", "nope", "clarify").returncode, 0)
        self.assertNotEqual(self.cli("start", "../escape", "--mode", "quick").returncode, 0)
        self.assertFalse(os.path.exists(self.path(".ariadne", "escape")))

    def test_switching_from_quick_to_full_changes_the_mode(self):
        self.open_run("grow", "quick")
        self.cli("start", "grow", "--mode", "full")
        self.assertEqual(self.run_state("grow")["mode"], "full")


class StateTest(RunCase):
    def full_run_to_wave_two(self):
        folder = self.open_run()
        with open(os.path.join(folder, "note.md"), "w") as f:
            f.write(NOTE)
        for step in ("clarify", "note", "check", "approval", "execute"):
            self.cli("step", "rate", step)
        with open(os.path.join(folder, "ledger.md"), "a") as f:
            f.write("wave 1 base: abc\nRuling: T1 owns the config file\n")
        note = "note: {}/note.md".format(folder)
        self.dispatch("executor", [note, "task: T1"], reply="DONE")
        self.dispatch("executor", [note, "task: T2"], reply="DONE_WITH_CONCERNS")
        self.dispatch("verifier", [note, "wave: 1", "package: {}/wave1.diff".format(folder)], reply="BLOCKER 0, WARNING 1, INFO 0")
        self.dispatch("reviewer", ["lens: quality", note, "task: T1"], reply="BLOCKER 0, WARNING 0, INFO 2")
        return folder, note

    def test_tasks_and_waves_follow_the_dispatches(self):
        folder, note = self.full_run_to_wave_two()
        run = self.run_state()
        self.assertEqual(run["current"], "execute")
        self.assertEqual([s["state"] for s in run["rail"]][:9],
                         ["done", "done", "done", "done", "done", "done", "done", "active", "pending"])
        w1, w2 = run["waves"]
        self.assertEqual(w1["status"], "fixing")
        self.assertEqual([t["status"] for t in w1["tasks"]], ["merged", "merged"])
        self.assertEqual((w1["tasks"][0]["name"], w1["tasks"][0]["risk"]), ("Token bucket store", "risky"))
        self.assertTrue(w2["design_review"])
        self.assertEqual(w2["status"], "pending")

        self.dispatch("executor", [note, "findings: {}/wave1-findings.md".format(folder)], reply="DONE")
        self.dispatch("verifier", [note, "wave: 1", "recheck: {}/wave1-findings.md".format(folder)], reply="BLOCKER 0, WARNING 0, INFO 0")
        with open(os.path.join(folder, "ledger.md"), "a") as f:
            f.write("wave 2 base: def\n")
        self.dispatch("executor", [note, "task: T3"])
        run = self.run_state()
        w1, w2 = run["waves"]
        self.assertEqual(w1["status"], "passed")
        self.assertEqual(w1["fix_rounds"], 1)
        self.assertEqual([t["status"] for t in w1["tasks"]], ["verified", "verified"])
        self.assertEqual((w2["status"], w2["tasks"][0]["status"]), ("building", "running"))
        self.assertEqual([(a["role"], a.get("task")) for a in run["running"]], [("executor", "T3")])
        self.assertEqual(run["findings"], {"blocker": 0, "warning": 1, "info": 2})
        self.assertEqual(run["rulings"], 1)
        self.assertEqual(run["dispatches"]["executor"], 4)

    def test_a_wave_with_open_findings_passes_once_the_next_wave_starts(self):
        # The orchestrator settled wave 1's warning without a logged fix and recheck
        # (a ruling, or a fix it made itself), then started wave 2.
        folder, note = self.full_run_to_wave_two()
        with open(os.path.join(folder, "ledger.md"), "a") as f:
            f.write("wave 2 base: def\n")
        w1, w2 = self.run_state()["waves"]
        self.assertEqual(w1["status"], "passed")
        self.assertEqual([t["status"] for t in w1["tasks"]], ["verified", "verified"])
        self.assertEqual((w2["status"], w2["tasks"][0]["status"]), ("building", "pending"))

    def test_every_wave_passes_once_the_run_leaves_the_build_step(self):
        folder, note = self.full_run_to_wave_two()
        with open(os.path.join(folder, "ledger.md"), "a") as f:
            f.write("wave 2 base: def\n")
        self.dispatch("executor", [note, "task: T3"], reply="DONE")
        self.dispatch("verifier", [note, "wave: 2", "package: {}/wave2.diff".format(folder)], reply="BLOCKER 1, WARNING 0, INFO 0")
        self.assertEqual(self.run_state()["waves"][1]["status"], "fixing")
        self.cli("step", "rate", "record")
        run = self.run_state()
        self.assertEqual([w["status"] for w in run["waves"]], ["passed", "passed"])
        self.assertEqual([t["status"] for w in run["waves"] for t in w["tasks"]], ["verified"] * 3)

    def test_a_stopped_wave_stays_stopped_when_the_run_moves_on(self):
        folder, note = self.full_run_to_wave_two()
        findings = "findings: {}/wave1-findings.md".format(folder)
        recheck = "recheck: {}/wave1-findings.md".format(folder)
        for _ in range(2):
            self.dispatch("executor", [note, findings], reply="DONE")
            self.dispatch("verifier", [note, "wave: 1", recheck], reply="BLOCKER 0, WARNING 1, INFO 0")
        self.cli("step", "rate", "record")
        self.assertEqual(self.run_state()["waves"][0]["status"], "stopped")

    def test_approval_shows_as_waiting(self):
        self.open_run()
        self.cli("step", "rate", "approval")
        run = self.run_state()
        self.assertEqual(run["status"], "waiting")
        self.assertEqual(next(s for s in run["rail"] if s["key"] == "approval")["state"], "waiting")

    def test_a_run_log_line_with_the_slug_finishes_the_run(self):
        self.open_run("q", "quick")
        self.cli("step", "q", "test")
        self.assertEqual(self.run_state("q")["status"], "running")
        with open(self.path(".ariadne", "runs.jsonl"), "a") as f:
            f.write('{"mode":"quick","minutes":4,"slug":"q"}\nnot json\n')
        run = self.run_state("q")
        self.assertEqual(run["status"], "done")
        self.assertEqual(run["run_log"]["minutes"], 4)
        self.assertTrue(all(s["state"] == "done" for s in run["rail"]))
        self.assertEqual(run["running"], [])

    def test_quick_mode_has_its_own_rail(self):
        self.open_run("q", "quick")
        self.cli("step", "q", "checks")
        rail = self.run_state("q")["rail"]
        self.assertEqual([s["key"] for s in rail],
                         ["prior-work", "locate", "brief", "grill", "test", "build", "checks", "record", "done"])
        self.assertEqual([s["state"] for s in rail],
                         ["done", "done", "done", "done", "done", "done", "active", "pending", "pending"])

    def test_a_grilling_waits_on_the_user_and_counts_its_decisions(self):
        folder = self.open_run("f", "full")
        self.cli("step", "f", "brief")
        self.cli("step", "f", "grill")
        with open(os.path.join(folder, "ledger.md"), "a") as f:
            f.write("Decision: D-1 limits are per account (user)\nDecision: D-2 fail at once with 429 (user)\n")
        run = self.run_state("f")
        self.assertEqual((run["status"], run["current"], run["decisions"]), ("waiting", "grill", 2))
        self.assertEqual(next(s for s in run["rail"] if s["key"] == "grill")["state"], "waiting")
        self.edit(".ariadne", "work", "f", "note.md")
        run = self.run_state("f")
        self.assertEqual((run["status"], run["current"]), ("running", "note"))

    def test_the_page_reads_a_committed_note_and_the_hook_follows_its_edits(self):
        self.open_run("rate", "full", notes=None)
        note = watch.parse_ledger(watch.read_lines(self.path(".ariadne", "work", "rate", "ledger.md")))["note"]
        self.cli("step", "rate", "brief")
        os.makedirs(os.path.dirname(self.path(note)), exist_ok=True)
        with open(self.path(note), "w") as f:
            f.write(NOTE)
        self.edit(note)
        run = self.run_state("rate")
        self.assertEqual(run["current"], "note")
        self.assertEqual([t["id"] for w in run["waves"] for t in w["tasks"]], ["T1", "T2", "T3"])

    def test_an_edit_after_a_quick_grilling_moves_the_page_on(self):
        self.open_run("q", "quick")
        self.cli("step", "q", "grill")
        self.edit("src", "export.py")
        self.assertEqual(self.run_state("q")["current"], "build")

    def edit(self, *parts):
        self.run_hook({"tool_name": "Edit", "hook_event_name": "PostToolUse", "cwd": self.root,
                       "tool_input": {"file_path": self.path(*parts)}})

    def steps(self, slug):
        return [s["name"] for s in watch.parse_ledger(
            watch.read_lines(self.path(".ariadne", "work", slug, "ledger.md")))["steps"]]

    def test_the_first_edit_after_a_quick_brief_moves_the_page_on(self):
        self.open_run("q", "quick")
        self.cli("step", "q", "brief")
        self.assertEqual(self.run_state("q")["status"], "waiting")
        self.edit("tests", "test_export.py")
        run = self.run_state("q")
        self.assertEqual((run["status"], run["current"]), ("running", "test"))
        self.edit("src", "export.py")
        self.assertEqual(self.run_state("q")["current"], "build")
        self.edit("src", "export.py")
        self.assertEqual(self.steps("q"), ["brief", "test", "build"])

    def test_a_source_edit_straight_after_the_brief_goes_to_build(self):
        self.open_run("q", "quick")
        self.cli("step", "q", "brief")
        self.edit("api", "export.py")
        self.assertEqual(self.run_state("q")["current"], "build")

    def test_a_late_step_from_the_agent_does_not_move_the_page_back(self):
        self.open_run("q", "quick")
        self.cli("step", "q", "brief")
        self.edit("src", "export.py")
        self.cli("step", "q", "test")
        self.assertEqual(self.run_state("q")["current"], "build")
        self.cli("step", "q", "checks")
        self.assertEqual(self.run_state("q")["current"], "checks")

    def test_edits_never_move_a_run_past_build_or_out_of_done(self):
        self.open_run("q", "quick")
        self.cli("step", "q", "checks")
        self.edit("src", "export.py")
        self.cli("step", "q", "done")
        self.edit("src", "export.py")
        self.assertEqual(self.steps("q"), ["checks", "done"])

    def test_edits_in_the_run_folder_and_outside_the_repo_are_ignored_in_quick_mode(self):
        self.open_run("q", "quick")
        self.cli("step", "q", "brief")
        self.edit(".ariadne", "work", "q", "ledger.md")
        self.run_hook({"tool_name": "Write", "hook_event_name": "PostToolUse", "cwd": self.root,
                       "tool_input": {"file_path": "/tmp/elsewhere.py"}})
        self.run_hook({"tool_name": "Edit", "hook_event_name": "PreToolUse", "cwd": self.root,
                       "tool_input": {"file_path": self.path("src", "a.py")}})
        self.assertEqual(self.steps("q"), ["brief"])

    def test_full_mode_moves_to_note_on_its_edit_and_to_execute_on_the_first_executor(self):
        folder = self.open_run("f", "full")
        self.cli("step", "f", "brief")
        self.edit("src", "export.py")
        self.assertEqual(self.steps("f"), ["brief"])
        self.edit(".ariadne", "work", "f", "note.md")
        self.assertEqual(self.run_state("f")["current"], "note")
        self.cli("step", "f", "approval")
        self.assertEqual(self.run_state("f")["status"], "waiting")
        self.dispatch("executor", ["note: {}/note.md".format(folder), "task: T1"])
        run = self.run_state("f")
        self.assertEqual((run["status"], run["current"]), ("running", "execute"))

    def test_brief_shows_as_waiting_in_both_modes(self):
        for slug, mode in (("q", "quick"), ("f", "full")):
            self.open_run(slug, mode)
            rail = self.run_state(slug)["rail"]
            self.assertNotIn("waiting", [s["state"] for s in rail], mode)
            self.cli("step", slug, "brief")
            run = self.run_state(slug)
            self.assertEqual(run["status"], "waiting", mode)
            self.assertEqual(next(s for s in run["rail"] if s["key"] == "brief")["state"], "waiting", mode)
            self.cli("step", slug, "test" if mode == "quick" else "note")
            run = self.run_state(slug)
            self.assertEqual(run["status"], "running", mode)
            self.assertEqual(next(s for s in run["rail"] if s["key"] == "brief")["state"], "done", mode)

    def test_replies_without_a_call_id_close_the_matching_dispatch(self):
        folder = self.open_run()
        self.dispatch("checker", ["note: {}/note.md".format(folder)], reply="BLOCKER 0, WARNING 0, INFO 1", use_id=False)
        run = self.run_state()
        self.assertEqual(len(run["agents"]), 1)
        self.assertEqual(run["running"], [])

    def test_runs_waiting_or_running_come_first(self):
        self.open_run("finished", "quick")
        self.cli("step", "finished", "done")
        self.open_run("live", "quick")
        os.utime(self.path(".ariadne", "work", "live", "ledger.md"), (1e9, 1e9))
        self.assertEqual([r["slug"] for r in watch.state(self.root)["runs"]], ["live", "finished"])


class ServerTest(RunCase):
    def setUp(self):
        super().setUp()
        self.open_run()
        self.server = watch.PageServer(("127.0.0.1", 0), watch.Handler)
        self.port = self.server.server_address[1]
        watch.Handler.root, watch.Handler.port = self.root, self.port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def get(self, path, host=None):
        req = urllib.request.Request("http://127.0.0.1:{}{}".format(self.port, path))
        if host:
            req.add_header("Host", host)
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.headers.get("Content-Type"), r.read()

    def test_the_server_starts_without_a_dns_lookup(self):
        with unittest.mock.patch("socket.getfqdn", side_effect=AssertionError("looked up a name")):
            server = watch.PageServer(("127.0.0.1", 0), watch.Handler)
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_name, "127.0.0.1")

    def test_the_page_and_the_state_are_served(self):
        status, kind, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", kind)
        self.assertIn(b"EventSource", body)
        status, kind, body = self.get("/state")
        self.assertEqual(json.loads(body)["runs"][0]["slug"], "rate")

    def test_the_stream_sends_the_state_first(self):
        req = urllib.request.Request("http://127.0.0.1:{}/events".format(self.port))
        with urllib.request.urlopen(req, timeout=5) as r:
            line = r.readline()
        self.assertTrue(line.startswith(b"data: "))
        self.assertEqual(json.loads(line[6:])["runs"][0]["slug"], "rate")

    def test_other_hosts_and_paths_are_refused(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get("/state", host="attacker.example:{}".format(self.port))
        self.assertEqual(e.exception.code, 403)
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get("/../../etc/passwd")
        self.assertEqual(e.exception.code, 404)


class PluginTest(unittest.TestCase):
    def test_the_plugin_registers_the_hook_on_the_agent_tool(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            hooks = json.load(f)["hooks"]
        for event in ("PreToolUse", "PostToolUse"):
            group = next(g for g in hooks[event] if "Agent" in g["matcher"].split("|"))
            self.assertIn("scripts/progress-hook", group["hooks"][0]["command"])
        post = next(g for g in hooks["PostToolUse"] if "Agent" in g["matcher"].split("|"))
        self.assertIn("SubagentHandback", post["matcher"].split("|"))
        stop = hooks["SubagentStop"][0]
        self.assertNotIn("matcher", stop)
        self.assertIn("scripts/progress-hook", stop["hooks"][0]["command"])


class LaunchTest(RunCase):
    def test_start_launches_one_page_and_stop_ends_it(self):
        p = self.cli("start", "rate", "--mode", "full", "--request", "x")
        self.addCleanup(self.cli, "stop")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertRegex(p.stdout, r"Progress: http://127\.0\.0\.1:\d+/")
        url = watch.running_url(self.root)
        self.assertIsNotNone(url)
        again = self.cli("start", "other", "--mode", "quick")
        self.assertIn(url, again.stdout)
        self.assertIn("Stopped", self.cli("stop").stdout)
        for _ in range(30):
            if watch.running_url(self.root) is None:
                break
            threading.Event().wait(0.1)
        self.assertIsNone(watch.running_url(self.root))


if __name__ == "__main__":
    unittest.main()
