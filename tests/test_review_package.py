import os
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "skills", "ariadne", "scripts", "review-package")


class ReviewPackageCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.git("init", "-q", "-b", "main")
        self.commit({"a.py": "one\n", "b.py": "one\n"}, "base")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.commit({"a.py": "two\n", "b.py": "two\n", ".ariadne/work/x/note.md": "note\n"}, "change both")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=self.root, check=True, capture_output=True, text=True,
        ).stdout

    def commit(self, files, message):
        for rel, text in files.items():
            path = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(text)
        self.git("add", "-A", "-f")
        self.git("commit", "-q", "-m", message)

    def package(self, *args):
        out = os.path.join(self.root, ".ariadne", "work", "x", "p.diff")
        p = subprocess.run([SCRIPT, self.base, "HEAD", out, *args], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(out) as f:
            return f.read(), p.stdout

    def test_whole_diff_without_working_paper(self):
        text, printed = self.package()
        self.assertIn("base: " + self.base, text)
        self.assertIn("change both", text)
        self.assertIn("+++ b/a.py", text)
        self.assertIn("+++ b/b.py", text)
        self.assertNotIn("note.md", text)
        self.assertIn("lines", printed)

    def test_limited_to_paths(self):
        text, _ = self.package("--", "a.py")
        self.assertIn("+++ b/a.py", text)
        self.assertNotIn("b.py", text)

    def test_bad_commit_fails(self):
        p = subprocess.run([SCRIPT, "nope", "HEAD", "/dev/null"], cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)

    def test_usage(self):
        p = subprocess.run([SCRIPT], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
