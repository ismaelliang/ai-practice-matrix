import unittest

from diffkit import split_lines, unified_diff


class SplitLinesTests(unittest.TestCase):
    def test_split_lines(self):
        self.assertEqual(split_lines(""), [])
        self.assertEqual(split_lines("\n"), ["\n"])
        self.assertEqual(split_lines("a\nb"), ["a\n", "b"])
        self.assertEqual(split_lines("a\nb\n"), ["a\n", "b\n"])


class BasicDiffTests(unittest.TestCase):
    def test_identical_returns_empty(self):
        self.assertEqual(unified_diff("", ""), "")
        self.assertEqual(unified_diff("a\nb\n", "a\nb\n"), "")

    def test_whole_file_replacement(self):
        self.assertEqual(
            unified_diff("a\nb\n", "x\ny\n"),
            "--- a\n+++ b\n@@ -1,2 +1,2 @@\n-a\n-b\n+x\n+y\n",
        )


if __name__ == "__main__":
    unittest.main()
