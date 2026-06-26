import unittest

from ccrule_check.globmatch import glob_match


class TestGlobMatch(unittest.TestCase):
    def test_double_star_recursive(self):
        self.assertTrue(glob_match("src/**", "src/a/b/c.py"))
        self.assertTrue(glob_match("src/**", "src/a.py"))
        self.assertTrue(glob_match("docs/design/**", "docs/design/x-api.yaml"))

    def test_single_star_not_cross_slash(self):
        self.assertTrue(glob_match("src/*.py", "src/a.py"))
        self.assertFalse(glob_match("src/*.py", "src/a/b.py"))

    def test_exact(self):
        self.assertTrue(glob_match("CLAUDE.md", "CLAUDE.md"))
        self.assertFalse(glob_match("CLAUDE.md", "docs/CLAUDE.md"))

    def test_leading_dotslash_normalized(self):
        self.assertTrue(glob_match("src/**", "./src/a.py"))


if __name__ == "__main__":
    unittest.main()
