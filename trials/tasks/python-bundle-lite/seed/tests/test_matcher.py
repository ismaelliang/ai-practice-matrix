import unittest

from ignore_rules import IgnoreMatcher


class BasicMatcherTests(unittest.TestCase):
    def test_skips_comments_and_blank_lines(self):
        matcher = IgnoreMatcher(["# comment", "", "   ", "*.log"])
        self.assertTrue(matcher.is_ignored("debug.log"))
        self.assertFalse(matcher.is_ignored("debug.txt"))

    def test_basename_globs_match_nested_paths(self):
        matcher = IgnoreMatcher(["*.log", "secret.txt"])
        self.assertTrue(matcher.is_ignored("debug.log"))
        self.assertTrue(matcher.is_ignored("logs/debug.log"))
        self.assertTrue(matcher.is_ignored("docs/secret.txt"))
        self.assertFalse(matcher.is_ignored("docs/secret.txt.bak"))

    def test_directory_name_matches_directory(self):
        matcher = IgnoreMatcher(["build/"])
        self.assertTrue(matcher.is_ignored("build", is_dir=True))
        self.assertFalse(matcher.is_ignored("rebuild", is_dir=True))
        self.assertTrue(matcher.is_ignored("other/build", is_dir=True))


if __name__ == "__main__":
    unittest.main()
