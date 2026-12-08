import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINT = os.path.join(ROOT, "skills", "ariadne", "scripts", "note-lint")

NOTE = """# Tags

Request: add tags to notes and a filter
Prior work: storage-1 (in force, respected)

## Decisions
D-1: Tags are stored as a list on each note (user)
D-2: Tag names are lower-cased on input (my call)   entry: storage

## Proposed entries
### storage-new: Tag names are lower-cased on input (2026-11-28)
What: Tags are normalised to lower case when saved.
Why: Filters must not miss a note over capitalisation.
Source: this change

## Discretion
Naming of helper functions.

## Deferred
Tag renaming.

## Acceptance
A-1: `notes list --tag x` prints only notes tagged x
A-2: A note saved without tags loads with an empty list

## Tasks

Waves: 1 (T1, T2), 2 (T3, design-review: yes)

### T1: Store tags   wave: 1   risk: risky   covers: D-1, D-2, A-2
Files: src/notes/store.py, tests/test_store.py
Read first: docs/areas/storage.md (storage-1)
Produces: `add(text, tags=None)`, notes carry `"tags": list[str]`
Do: Add the field, lower-case on input, default to an empty list for old files.
Check: python3 -m unittest tests.test_store, all pass
Done: old files load, new notes carry tags

### T2: Filter helper   wave: 1   risk: normal   covers: A-1
Files: src/notes/query.py, tests/test_query.py
Produces: `with_tag(notes, tag)`
Do: Return the notes carrying the tag, compared in lower case.
Check: python3 -m unittest tests.test_query, all pass
Done: helper returns matching notes

### T3: CLI flag   wave: 2   risk: normal   covers: A-1
Files: src/notes/cli.py, tests/test_cli.py
Consumes: `with_tag(notes, tag)` from T2
Do: Add `--tag` to `list` and pass it to the helper.
Check: python3 -m unittest tests.test_cli, all pass
Done: the flag filters output
"""


class NoteLintCase(unittest.TestCase):
    def lint(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write(text)
        self.addCleanup(os.remove, f.name)
        p = subprocess.run([sys.executable, LINT, f.name], capture_output=True, text=True)
        return p.returncode, p.stdout

    def fails(self, old, new, *fragments):
        self.assertIn(old, NOTE)
        code, out = self.lint(NOTE.replace(old, new))
        self.assertEqual(code, 1, out)
        for fragment in fragments:
            self.assertIn(fragment, out)

    def test_valid_note_passes(self):
        self.assertEqual(self.lint(NOTE), (0, ""))

    def test_an_outcome_after_the_tasks_passes(self):
        code, out = self.lint(NOTE + "\n## Outcome\nBuilt: T1 as planned\nRulings: none\n"
                                     "Verified: wave 1 passed\nFinal review: skipped (one wave)\n")
        self.assertEqual(code, 0, out)

    def test_fenced_code_in_a_task(self):
        self.fails("Do: Add `--tag`", "```python\nprint(1)\n```\nDo: Add `--tag`", "ERROR", "T3", "code")

    def test_fenced_code_above_tasks_is_allowed(self):
        code, out = self.lint(NOTE.replace("Naming of helper functions.", "```\nexample output\n```"))
        self.assertEqual(code, 0, out)

    def test_uncovered_ids(self):
        self.fails("covers: D-1, D-2, A-2", "covers: D-1, A-2", "D-2", "no task covers")

    def test_unknown_id_in_covers(self):
        self.fails("covers: A-1\nFiles: src/notes/cli.py", "covers: A-1, A-9\nFiles: src/notes/cli.py", "T3", "A-9")

    def test_unknown_id_in_task_text(self):
        self.fails("Do: Return the notes", "Do: As D-7 says, return the notes", "T2", "D-7")

    def test_duplicate_decision_id(self):
        self.fails("D-2: Tag names", "D-1: Tag names", "D-1", "twice")

    def test_missing_files_and_check(self):
        self.fails("Files: src/notes/query.py, tests/test_query.py\n", "", "T2", "Files")
        self.fails("Check: python3 -m unittest tests.test_query, all pass\n", "", "T2", "Check")

    def test_missing_wave_and_risk(self):
        self.fails("### T2: Filter helper   wave: 1   risk: normal", "### T2: Filter helper   risk: normal", "T2", "wave")
        self.fails("### T2: Filter helper   wave: 1   risk: normal", "### T2: Filter helper   wave: 1", "T2", "risk")
        self.fails("risk: risky", "risk: high", "T1", "normal or risky")

    def test_duplicate_task(self):
        self.fails("### T2: Filter helper", "### T1: Filter helper", "T1", "twice")

    def test_waves_line(self):
        self.fails("Waves: 1 (T1, T2), 2 (T3, design-review: yes)\n", "", "Waves")
        self.fails("1 (T1, T2), 2 (T3", "1 (T1), 2 (T2, T3", "T2", "wave 1", "wave 2")
        self.fails("1 (T1, T2)", "1 (T1)", "T2", "not in the Waves line")
        self.fails("1 (T1, T2)", "1 (T1, T2, T9)", "T9", "no such task")

    def test_same_wave_tasks_share_a_file(self):
        self.fails("Files: src/notes/query.py, tests/test_query.py", "Files: src/notes/query.py, tests/test_store.py",
                   "tests/test_store.py", "T1", "T2")

    def test_same_file_in_different_waves_is_allowed(self):
        code, out = self.lint(NOTE.replace("Files: src/notes/cli.py, tests/test_cli.py", "Files: src/notes/cli.py, tests/test_query.py"))
        self.assertEqual(code, 0, out)

    def test_entry_mark_needs_proposed_entries(self):
        start, end = NOTE.index("## Proposed entries"), NOTE.index("## Discretion")
        code, out = self.lint(NOTE[:start] + NOTE[end:])
        self.assertEqual(code, 1)
        self.assertIn("Proposed entries", out)

    def test_missing_sections(self):
        self.fails("## Acceptance", "## Outcomes", "## Acceptance")

    def test_more_than_five_files_warns_but_passes(self):
        code, out = self.lint(NOTE.replace("Files: src/notes/cli.py, tests/test_cli.py", "Files: a.py, b.py, c.py, d.py, e.py, f.py"))
        self.assertEqual(code, 0)
        self.assertIn("WARNING", out)
        self.assertIn("6 files", out)


if __name__ == "__main__":
    unittest.main()
