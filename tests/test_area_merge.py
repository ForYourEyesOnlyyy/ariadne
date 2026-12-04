"""area-merge and area-sync against real git merges, rebases and branches."""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MERGE = os.path.join(ROOT, "memory", "area-merge")
SYNC = os.path.join(ROOT, "memory", "area-sync")
LINT = os.path.join(ROOT, "memory", "area-lint")

INDEX = """# Areas

| Area | Terms | Paths |
|---|---|---|
| [billing](billing.md) | refund, invoice | src/billing/** |
| [api](api.md) | endpoint, request | src/api/** |
"""

BILLING = """# Billing

## In force
### billing-1: Refunds go through the ledger (2026-03-02)
What: Every refund is a ledger entry.
Why: Finance reconciles from the ledger.
Source: PR 3

## Tried and dropped
"""

API = """# API

## In force

## Tried and dropped
"""


def entry(eid, title, why="Because.", extra=""):
    return "### {}: {} (2026-11-01)\nWhat: {}.\nWhy: {}\n{}Source: PR 9\n".format(eid, title, title, why, extra)


class Repo:
    def __init__(self, path):
        self.path = path
        self.git("init", "-q", "-b", "develop")
        self.git("config", "user.email", "max@example.com")
        self.git("config", "user.name", "Max")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args, ok=True):
        p = subprocess.run(["git", "-C", self.path, *args], capture_output=True, text=True)
        if ok:
            assert p.returncode == 0, p.stdout + p.stderr
        return p

    def write(self, rel, text):
        full = os.path.join(self.path, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)

    def read(self, rel):
        with open(os.path.join(self.path, rel)) as f:
            return f.read()

    def append_entry(self, rel, text, section="## Tried and dropped"):
        body = self.read(rel)
        at = body.index(section)
        before = body[:at].rstrip("\n") + "\n\n" if "### " in body[:at] else body[:at].rstrip("\n") + "\n"
        self.write(rel, before + text + "\n" + body[at:])

    def commit(self, message, author="Max"):
        self.git("add", "-A")
        self.git("-c", "user.name=" + author, "commit", "-q", "-m", message)

    def run(self, script, *args):
        return subprocess.run([sys.executable, script, *args], cwd=self.path, capture_output=True, text=True)


class MergeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(self.tmp.name)
        r = self.repo
        r.write("src/billing/refund.py", "x = 1\n")
        r.write("src/api/routes.py", "y = 1\n")
        r.write("docs/areas/INDEX.md", INDEX)
        r.write("docs/areas/billing.md", BILLING)
        r.write("docs/areas/api.md", API)
        r.commit("start")

    def tearDown(self):
        self.tmp.cleanup()

    def branch_adds(self, branch, eid, title, base="develop", author="Max"):
        r = self.repo
        r.git("checkout", "-q", base)
        r.git("checkout", "-q", "-B", branch)
        r.append_entry("docs/areas/billing.md", entry(eid, title))
        r.commit("record " + title, author)

    def lint_ok(self):
        p = self.repo.run(LINT)
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_same_new_id_on_both_sides_keeps_both_and_renumbers_the_branch(self):
        r = self.repo
        self.branch_adds("feature", "billing-2", "Refunds over 30 days need review")
        self.branch_adds("develop", "billing-2", "Invoices are immutable once sent")
        r.git("checkout", "-q", "feature")
        self.assertNotEqual(r.git("merge", "-q", "develop", ok=False).returncode, 0)
        p = r.run(MERGE, "--shared", "develop")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("billing-2 from ours is now billing-3", p.stdout)
        text = r.read("docs/areas/billing.md")
        self.assertIn("### billing-2: Invoices are immutable once sent", text)
        self.assertIn("### billing-3: Refunds over 30 days need review", text)
        self.assertNotIn("<<<<<<<", text)
        self.lint_ok()
        r.git("commit", "-q", "--no-edit")

    def test_merging_into_develop_renumbers_the_incoming_entry(self):
        r = self.repo
        self.branch_adds("feature", "billing-2", "Refunds over 30 days need review")
        self.branch_adds("develop", "billing-2", "Invoices are immutable once sent")
        r.git("checkout", "-q", "develop")
        r.git("merge", "-q", "feature", ok=False)
        p = r.run(MERGE, "--shared", "develop")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("billing-2 from theirs is now billing-3", p.stdout)
        self.assertIn("### billing-3: Refunds over 30 days", r.read("docs/areas/billing.md"))
        self.lint_ok()

    def test_references_written_by_the_renumbered_side_follow_it(self):
        r = self.repo
        r.git("checkout", "-q", "-B", "feature")
        r.append_entry("docs/areas/billing.md", entry("billing-2", "Refunds over 30 days need review"))
        r.append_entry("docs/areas/billing.md", entry("billing-3", "Review is manual", extra="Related: billing-2\n"))
        r.commit("two entries")
        self.branch_adds("develop", "billing-2", "Invoices are immutable once sent")
        r.git("checkout", "-q", "feature")
        r.git("merge", "-q", "develop", ok=False)
        p = r.run(MERGE, "--shared", "develop")
        self.assertEqual(p.returncode, 0, p.stdout)
        text = r.read("docs/areas/billing.md")
        self.assertIn("### billing-4: Refunds over 30 days", text)
        self.assertIn("Related: billing-4", text)
        self.lint_ok()

    def test_an_entry_changed_on_both_sides_is_left_for_a_person(self):
        r = self.repo
        r.git("checkout", "-q", "-B", "feature")
        r.write("docs/areas/billing.md", BILLING.replace("Finance reconciles from the ledger.", "Audit needs it."))
        r.commit("why changed")
        r.git("checkout", "-q", "develop")
        r.write("docs/areas/billing.md", BILLING.replace("Finance reconciles from the ledger.", "Tax needs it."))
        r.commit("why changed too")
        r.git("checkout", "-q", "feature")
        r.git("merge", "-q", "develop", ok=False)
        p = r.run(MERGE, "--shared", "develop")
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("CONFLICT docs/areas/billing.md: billing-1 changed on both sides", p.stdout)
        self.assertIn("<<<<<<<", r.read("docs/areas/billing.md"))

    def test_a_move_on_one_side_and_a_new_entry_on_the_other_merge(self):
        r = self.repo
        r.git("checkout", "-q", "-B", "feature")
        moved = BILLING.replace(
            "## In force\n### billing-1: Refunds go through the ledger (2026-03-02)\nWhat: Every refund is a ledger entry.\n"
            "Why: Finance reconciles from the ledger.\nSource: PR 3\n\n## Tried and dropped\n",
            "## In force\n\n## Tried and dropped\n### billing-1: Refunds go through the ledger (dropped 2026-11-02)\n"
            "What: Every refund is a ledger entry.\nDropped because: The ledger moved to finance.\nSource: PR 3\n")
        self.assertNotEqual(moved, BILLING)
        r.write("docs/areas/billing.md", moved)
        r.commit("drop billing-1")
        self.branch_adds("develop", "billing-2", "Invoices are immutable once sent")
        r.git("checkout", "-q", "feature")
        # Git may merge these lines cleanly; make it stop so the helper does the work.
        r.write(".git/info/attributes", "*.md -merge\n")
        self.assertNotEqual(r.git("merge", "-q", "develop", ok=False).returncode, 0)
        p = r.run(MERGE, "--shared", "develop")
        self.assertEqual(p.returncode, 0, p.stdout)
        text = r.read("docs/areas/billing.md")
        self.assertLess(text.index("## Tried and dropped"), text.index("### billing-1"))
        self.assertLess(text.index("### billing-2"), text.index("## Tried and dropped"))
        self.lint_ok()

    def test_index_rows_changed_on_both_sides_keep_both(self):
        r = self.repo
        r.write("src/billing/tax.py", "t = 1\n")
        r.write("src/payments/pay.py", "p = 1\n")
        r.commit("more code")
        r.git("checkout", "-q", "-B", "feature")
        r.write("docs/areas/INDEX.md", INDEX.replace("refund, invoice | src/billing/**",
                                                     "refund, invoice, chargeback | src/billing/**, src/payments/**"))
        r.commit("widen billing")
        r.git("checkout", "-q", "develop")
        r.write("docs/areas/INDEX.md", INDEX.replace("refund, invoice", "refund, invoice, tax"))
        r.commit("tax term")
        r.git("checkout", "-q", "feature")
        r.git("merge", "-q", "develop", ok=False)
        p = r.run(MERGE, "--shared", "develop")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("| [billing](billing.md) | refund, invoice, chargeback, tax | src/billing/**, src/payments/** |",
                      r.read("docs/areas/INDEX.md"))
        self.lint_ok()

    def test_a_rebase_carries_the_renumbering_into_later_commits(self):
        r = self.repo
        self.branch_adds("feature", "billing-2", "Refunds over 30 days need review")
        body = r.read("docs/areas/billing.md").replace("What: Refunds over 30 days need review.",
                                                         "What: Refunds over 30 days need manual review.")
        r.write("docs/areas/billing.md", body)
        r.commit("narrow it")
        self.branch_adds("develop", "billing-2", "Invoices are immutable once sent")
        r.git("checkout", "-q", "feature")
        self.assertNotEqual(r.git("rebase", "-q", "develop", ok=False).returncode, 0)
        for _ in range(3):
            p = r.run(MERGE, "--shared", "develop")
            self.assertEqual(p.returncode, 0, p.stdout)
            done = r.git("-c", "core.editor=true", "rebase", "--continue", ok=False)
            if done.returncode == 0:
                break
        text = r.read("docs/areas/billing.md")
        self.assertIn("### billing-2: Invoices are immutable once sent", text)
        self.assertIn("### billing-3: Refunds over 30 days need review", text)
        self.assertIn("What: Refunds over 30 days need manual review.", text)
        self.lint_ok()

    def test_nothing_conflicted(self):
        p = self.repo.run(MERGE)
        self.assertEqual(p.returncode, 0)
        self.assertIn("No conflicted files", p.stdout)


class SyncCase(unittest.TestCase):
    """A branch cut before the record, synced with only its own changes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = r = Repo(self.tmp.name)
        r.write("src/billing/refund.py", "x = 1\n")
        r.write("src/api/routes.py", "y = 1\n")
        r.write("src/web/page.py", "w = 1\n")
        r.commit("start")
        r.git("checkout", "-q", "-b", "feature")
        r.write("src/billing/refund.py", "x = 2\n")
        r.write("src/reports/monthly.py", "m = 1\n")
        r.write("docs/specs/refund-window.md", "# Refund window\n")
        r.commit("refund window", author="Anna")
        r.git("checkout", "-q", "develop")
        r.write("docs/areas/INDEX.md", INDEX)
        r.write("docs/areas/billing.md", BILLING)
        r.write("docs/areas/api.md", API)
        r.write("src/web/page.py", "w = 2\n")
        r.commit("onboard")

    def tearDown(self):
        self.tmp.cleanup()

    def test_before_the_merge_it_lists_only_the_branch_and_reads_the_index_from_onto(self):
        r = self.repo
        r.git("checkout", "-q", "feature")
        p = r.run(SYNC, "--onto", "develop")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("was before the record", p.stdout)
        self.assertIn("Areas from the index in develop", p.stdout)
        self.assertIn("billing.md: 1 files, e.g. src/billing/refund.py", p.stdout)
        self.assertIn("src/reports/: 1", p.stdout)
        self.assertIn("docs/specs/refund-window.md", p.stdout)
        self.assertIn("Anna (1)", p.stdout)
        self.assertNotIn("src/web", p.stdout)

    def test_after_merging_develop_in_it_still_lists_only_the_branch(self):
        r = self.repo
        r.git("checkout", "-q", "feature")
        r.git("merge", "-q", "--no-edit", "develop")
        p = r.run(SYNC, "--onto", "develop")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("already had the record", p.stdout)
        self.assertIn("Areas from the index in this checkout", p.stdout)
        self.assertIn("billing.md: 1 files", p.stdout)
        self.assertNotIn("src/web", p.stdout)

    def test_a_sync_commit_sets_aside_what_it_covered(self):
        r = self.repo
        r.git("checkout", "-q", "feature")
        r.git("merge", "-q", "--no-edit", "develop")
        head = r.git("rev-parse", "HEAD").stdout.strip()
        r.append_entry("docs/areas/billing.md", entry("billing-2", "Refunds over 30 days need review"))
        r.git("add", "-A")
        r.git("commit", "-q", "-m", "docs(areas): sync feature\n\nAriadne-Synced: " + head)
        r.write("src/api/routes.py", "y = 2\n")
        r.commit("later work")
        p = r.run(SYNC, "--onto", "develop")
        self.assertIn("Last sync: " + head[:12], p.stdout)
        self.assertIn("api.md: 1 files", p.stdout)
        self.assertNotIn("billing.md:", p.stdout)

    def test_a_branch_merged_without_a_sync(self):
        r = self.repo
        r.git("merge", "-q", "--no-ff", "--no-edit", "feature")
        p = r.run(SYNC, "--onto", "develop", "--merge", "HEAD")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("billing.md: 1 files", p.stdout)
        self.assertIn("src/reports/: 1", p.stdout)
        self.assertNotIn("src/web", p.stdout)

    def test_no_record_on_onto(self):
        r = self.repo
        r.git("checkout", "-q", "feature")
        p = r.run(SYNC, "--onto", "feature")
        self.assertEqual(p.returncode, 1)
        self.assertIn("Onboard the repository first", p.stdout)


if __name__ == "__main__":
    unittest.main()
