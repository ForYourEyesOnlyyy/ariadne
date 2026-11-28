import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "memory"))
import areas  # noqa: E402


class GlobCase(unittest.TestCase):
    def check(self, glob, path, expected):
        self.assertEqual(bool(areas.glob_regex(glob).match(path)), expected, (glob, path))

    def test_double_star_crosses_folders(self):
        self.check("src/storage/**", "src/storage/a.py", True)
        self.check("src/storage/**", "src/storage/deep/a.py", True)
        self.check("src/storage/**", "src/storage.py", False)
        self.check("**/models.py", "models.py", True)
        self.check("**/models.py", "src/app/models.py", True)
        self.check("src/**/test_*.py", "src/test_a.py", True)
        self.check("src/**/test_*.py", "src/x/y/test_a.py", True)

    def test_single_star_stays_in_one_segment(self):
        self.check("src/*.py", "src/a.py", True)
        self.check("src/*.py", "src/sub/a.py", False)
        self.check("src/cli.py", "src/cli.pyc", False)
        self.check("src/a?.py", "src/ab.py", True)
        self.check("src/a?.py", "src/a/.py", False)

    def test_regex_characters_are_literal(self):
        self.check("src/a+b.py", "src/a+b.py", True)
        self.check("src/a.py", "src/axpy", False)


if __name__ == "__main__":
    unittest.main()
