import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINT = os.path.join(ROOT, "memory", "area-lint")

INDEX = """# Areas

| Area | Terms | Paths |
|---|---|---|
| [storage](storage.md) | save, load, persistence | src/storage/**, src/models.py |
| [cli](cli.md) | command line, output | src/cli.py |
"""

STORAGE = """# Storage

## In force
### storage-1: One JSON file, rewritten on each save (2026-03-02)
What: The whole task list is one JSON file, rewritten on every save.
Why: Simple, and safe against partial writes.
Rejected: SQLite (a dependency for no gain at this size).
Related: cli-1
Source: [storage design](../specs/storage.md)

### storage-3: Saves go through a temp file (2026-05-01)
What: Write to a temp file, then rename.
Why: A crash mid-write must not corrupt the list.
Supersedes: storage-2
Source: PR 12

## Tried and dropped
### storage-2: Append-only change log (dropped 2026-04-11)
Tried: Appending each change to a log, replayed on load.
Dropped because: Interleaved writers corrupted the log.
Retry only if: There is a single writer process.
Retried as: storage-3
Source: [storage design](../specs/storage.md)
"""

CLI = """# CLI

## In force
### cli-1: Dates are printed in ISO form (2026-03-05)
What: Every date in output is YYYY-MM-DD.
Why: Scripts parse the output.
Source: PR 7

## Tried and dropped
"""


class LintCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.write("docs/areas/INDEX.md", INDEX)
        self.write("docs/areas/storage.md", STORAGE)
        self.write("docs/areas/cli.md", CLI)
        self.write("docs/areas/README.md", "# How this record works\n")
        self.write("docs/specs/storage.md", "spec\n")
        self.write("src/storage/json_store.py", "")
        self.write("src/models.py", "")
        self.write("src/cli.py", "")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def edit(self, rel, old, new):
        path = os.path.join(self.root, rel)
        with open(path) as f:
            text = f.read()
        self.assertIn(old, text)
        self.write(rel, text.replace(old, new))

    def lint(self):
        p = subprocess.run(
            [sys.executable, LINT, "--root", self.root], capture_output=True, text=True
        )
        return p.returncode, p.stdout + p.stderr

    def assertFails(self, *fragments):
        code, out = self.lint()
        self.assertEqual(code, 1, out)
        for fragment in fragments:
            self.assertIn(fragment, out)

    def test_valid_record_passes(self):
        code, out = self.lint()
        self.assertEqual((code, out), (0, ""))

    def test_no_index_is_inert(self):
        os.remove(os.path.join(self.root, "docs/areas/INDEX.md"))
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_areas_folder_from_config(self):
        os.rename(
            os.path.join(self.root, "docs/areas"), os.path.join(self.root, "docs/record")
        )
        self.write(".ariadne/config.yaml", "areas: docs/record\n")
        self.edit("docs/record/cli.md", "Why: Scripts parse the output.\n", "")
        self.assertFails("docs/record/cli.md", "cli-1", "Why")

    def test_duplicate_id(self):
        self.edit("docs/areas/storage.md", "### storage-3:", "### storage-1:")
        self.assertFails("storage-1", "already used")

    def test_id_must_match_area(self):
        self.edit("docs/areas/cli.md", "### cli-1:", "### output-1:")
        self.assertFails("output-1", "cli-<n>")

    def test_missing_required_field_in_force(self):
        self.edit("docs/areas/cli.md", "Source: PR 7\n", "")
        self.assertFails("docs/areas/cli.md:4", "cli-1", "Source")

    def test_missing_required_field_dropped(self):
        self.edit(
            "docs/areas/storage.md", "Dropped because: Interleaved writers corrupted the log.\n", ""
        )
        self.assertFails("storage-2", "Dropped because")

    def test_moved_entry_may_keep_what_instead_of_tried(self):
        self.edit(
            "docs/areas/storage.md",
            "Tried: Appending each change to a log, replayed on load.",
            "What: Each change is appended to a log.\nWhy: Faster saves.",
        )
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_bad_heading(self):
        self.edit("docs/areas/cli.md", " (2026-03-05)", "")
        self.assertFails("docs/areas/cli.md:4", "(YYYY-MM-DD)")

    def test_dropped_heading_needs_dropped_date(self):
        self.edit("docs/areas/storage.md", "(dropped 2026-04-11)", "(2026-04-11)")
        self.assertFails("storage-2", "(dropped YYYY-MM-DD)")

    def test_unknown_field(self):
        self.edit("docs/areas/cli.md", "Why: Scripts", "Because: Scripts")
        self.assertFails("cli-1", "Because")

    def test_entry_too_long(self):
        self.edit(
            "docs/areas/cli.md",
            "Why: Scripts parse the output.\n",
            "Why: Scripts parse the output.\n" + "and more\n" * 8,
        )
        self.assertFails("cli-1", "8 lines")

    def test_related_must_resolve(self):
        self.edit("docs/areas/storage.md", "Related: cli-1", "Related: cli-9")
        self.assertFails("storage-1", "cli-9")

    def test_supersedes_target_must_be_dropped(self):
        self.edit("docs/areas/storage.md", "Supersedes: storage-2", "Supersedes: storage-1")
        self.assertFails("storage-3", "storage-1", "Tried and dropped")

    def test_retried_as_needs_supersedes_back(self):
        self.edit("docs/areas/storage.md", "Retried as: storage-3", "Retried as: storage-1")
        self.assertFails("storage-2", "storage-1", "Supersedes: storage-2")

    def test_source_link_must_exist(self):
        os.remove(os.path.join(self.root, "docs/specs/storage.md"))
        self.assertFails("storage-1", "../specs/storage.md")

    def test_missing_section(self):
        self.edit("docs/areas/cli.md", "## Tried and dropped\n", "")
        self.assertFails("docs/areas/cli.md", "## Tried and dropped")

    def test_unknown_section(self):
        self.write("docs/areas/cli.md", CLI + "\n## Changes\n- something\n")
        self.assertFails("docs/areas/cli.md", "## Changes")

    def test_index_row_without_file(self):
        os.remove(os.path.join(self.root, "docs/areas/cli.md"))
        self.assertFails("docs/areas/INDEX.md:6", "cli.md")

    def test_area_file_without_row(self):
        self.write("docs/areas/auth.md", "# Auth\n\n## In force\n\n## Tried and dropped\n")
        self.assertFails("docs/areas/auth.md", "INDEX.md")

    def test_stale_glob(self):
        os.remove(os.path.join(self.root, "src/cli.py"))
        self.assertFails("docs/areas/INDEX.md:6", "src/cli.py", "matches no file")

    def test_row_needs_terms_and_paths(self):
        self.edit("docs/areas/INDEX.md", "| command line, output | src/cli.py |", "| | |")
        self.assertFails("docs/areas/INDEX.md:6", "Terms", "Paths")

    def test_exclusion_globs(self):
        self.write("src/storage/generated_pb2.py", "")
        self.edit("docs/areas/INDEX.md", "src/storage/**, src/models.py", "src/storage/**, !src/storage/*_pb2.py, src/models.py")
        self.assertEqual(self.lint(), (0, ""))
        self.edit("docs/areas/INDEX.md", "| src/cli.py |", "| src/cli.py, !src/** |")
        self.assertFails("docs/areas/INDEX.md:6", "exclusions leave cli.md with no file")

    def test_coverage_report(self):
        self.write("src/storage/generated_pb2.py", "")
        self.write("src/other/x.py", "")
        self.edit("docs/areas/INDEX.md", "| src/cli.py |", "| src/cli.py, src/models.py |")
        p = subprocess.run([sys.executable, LINT, "--root", self.root, "--coverage"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("storage.md: 3", p.stdout)
        self.assertIn("cli.md: 2", p.stdout)
        self.assertIn("Files in more than one area (allowed): 1", p.stdout)
        self.assertIn("cli.md + storage.md: 1, e.g. src/models.py", p.stdout)
        self.assertIn("src/other/: 1", p.stdout)
        draft = os.path.join(self.root, "draft.md")
        with open(draft, "w") as f:
            f.write("| [all](all.md) | x | src/** |\n")
        p = subprocess.run([sys.executable, LINT, "--root", self.root, "--coverage", "--index", draft], capture_output=True, text=True)
        self.assertIn("all.md: 5", p.stdout)

    def test_a_row_with_too_many_globs(self):
        many = ", ".join("src/cli.py" for _ in range(16))
        self.edit("docs/areas/INDEX.md", "| src/cli.py |", "| " + many + " |")
        self.assertFails("docs/areas/INDEX.md:6", "16 globs", "limit is 15")

    def test_file_must_end_with_one_newline(self):
        self.write("docs/areas/cli.md", CLI + "\n")
        self.assertFails("docs/areas/cli.md", "exactly one newline")

    def test_all_problems_reported_at_once(self):
        self.edit("docs/areas/cli.md", "Source: PR 7\n", "")
        self.edit("docs/areas/storage.md", "Related: cli-1", "Related: cli-9")
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertEqual(len(out.strip().splitlines()), 2, out)

    def test_inside_git_ignored_files_do_not_satisfy_a_glob(self):
        subprocess.run(["git", "init", "-q", self.root], check=True)
        code, out = self.lint()
        self.assertEqual(code, 0, out)
        self.write(".gitignore", "src/cli.py\n")
        self.assertFails("src/cli.py", "matches no file")


if __name__ == "__main__":
    unittest.main()
