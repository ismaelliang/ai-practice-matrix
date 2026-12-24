import unittest

from diffkit import split_lines, unified_diff

MARK = "\\ No newline at end of file\n"


def lines(*items):
    return "".join(item + "\n" for item in items)


class SplitAndValidationTests(unittest.TestCase):
    def test_split_lines_edge_cases(self):
        self.assertEqual(split_lines(""), [])
        self.assertEqual(split_lines("\n"), ["\n"])
        self.assertEqual(split_lines("\n\n"), ["\n", "\n"])
        self.assertEqual(split_lines("a\r\nb\n"), ["a\r\n", "b\n"])
        self.assertEqual(split_lines("x"), ["x"])

    def test_argument_validation(self):
        for kwargs in (
            {"context": -1},
            {"context": True},
            {"context": 1.5},
            {"context": "3"},
            {"fromfile": None},
            {"tofile": 5},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    unified_diff("a\n", "b\n", **kwargs)
        with self.assertRaises(ValueError):
            unified_diff(None, "b\n")
        with self.assertRaises(ValueError):
            unified_diff("a\n", 5)

    def test_identical_and_custom_headers(self):
        self.assertEqual(unified_diff("", ""), "")
        self.assertEqual(unified_diff("a\nb\n", "a\nb\n", context=0), "")
        self.assertEqual(
            unified_diff("a\n", "b\n", fromfile="old.txt", tofile="new.txt"),
            "--- old.txt\n+++ new.txt\n@@ -1 +1 @@\n-a\n+b\n",
        )


class HunkFormattingTests(unittest.TestCase):
    def test_insertions(self):
        self.assertEqual(
            unified_diff("", "a\n"),
            "--- a\n+++ b\n@@ -0,0 +1 @@\n+a\n",
        )
        self.assertEqual(
            unified_diff("a\n", "b\na\n"),
            "--- a\n+++ b\n@@ -1 +1,2 @@\n+b\n a\n",
        )
        self.assertEqual(
            unified_diff("a\nc\n", "a\nb\nc\n"),
            "--- a\n+++ b\n@@ -1,2 +1,3 @@\n a\n+b\n c\n",
        )
        self.assertEqual(
            unified_diff("a\n", "a\nb\n"),
            "--- a\n+++ b\n@@ -1 +1,2 @@\n a\n+b\n",
        )

    def test_deletions(self):
        self.assertEqual(
            unified_diff("a\nb\n", ""),
            "--- a\n+++ b\n@@ -1,2 +0,0 @@\n-a\n-b\n",
        )
        self.assertEqual(
            unified_diff("a\nb\nc\n", "a\nc\n"),
            "--- a\n+++ b\n@@ -1,3 +1,2 @@\n a\n-b\n c\n",
        )

    def test_no_newline_markers(self):
        self.assertEqual(
            unified_diff("a", "b"),
            "--- a\n+++ b\n@@ -1 +1 @@\n-a\n" + MARK + "+b\n" + MARK,
        )
        self.assertEqual(
            unified_diff("a\n", "a"),
            "--- a\n+++ b\n@@ -1 +1 @@\n-a\n+a\n" + MARK,
        )
        self.assertEqual(
            unified_diff("a", "a\n"),
            "--- a\n+++ b\n@@ -1 +1 @@\n-a\n" + MARK + "+a\n",
        )
        self.assertEqual(
            unified_diff("a\nb", "a\nc"),
            "--- a\n+++ b\n@@ -1,2 +1,2 @@\n a\n-b\n" + MARK + "+c\n" + MARK,
        )

    def test_tie_break_prefers_deletion(self):
        self.assertEqual(
            unified_diff("a\nb\nc\n", "b\na\nc\n"),
            "--- a\n+++ b\n@@ -1,3 +1,3 @@\n-a\n b\n+a\n c\n",
        )
        self.assertEqual(
            unified_diff("a\nb\n", "b\na\n"),
            "--- a\n+++ b\n@@ -1,2 +1,2 @@\n-a\n b\n+a\n",
        )

    def test_content_preserved(self):
        self.assertEqual(
            unified_diff("a\r\nb\n", "a\r\nc\n"),
            "--- a\n+++ b\n@@ -1,2 +1,2 @@\n a\r\n-b\n+c\n",
        )
        self.assertEqual(
            unified_diff("caf\u00e9\n", "caf\u00e9!\n"),
            "--- a\n+++ b\n@@ -1 +1 @@\n-caf\u00e9\n+caf\u00e9!\n",
        )


class HunkGroupingTests(unittest.TestCase):
    def test_two_hunks_default_context(self):
        before = lines(*["l%d" % i for i in range(1, 13)])
        after_lines = ["X" if i in (2, 10) else "l%d" % i for i in range(1, 13)]
        expected = (
            "--- a\n+++ b\n"
            "@@ -1,5 +1,5 @@\n l1\n-l2\n+X\n l3\n l4\n l5\n"
            "@@ -7,6 +7,6 @@\n l7\n l8\n l9\n-l10\n+X\n l11\n l12\n"
        )
        self.assertEqual(unified_diff(before, lines(*after_lines)), expected)

    def test_merge_when_gap_equals_two_context(self):
        before = lines(*["l%d" % i for i in range(1, 13)])
        after_lines = ["X" if i in (1, 8) else "l%d" % i for i in range(1, 13)]
        expected = (
            "--- a\n+++ b\n"
            "@@ -1,11 +1,11 @@\n-l1\n+X\n l2\n l3\n l4\n l5\n l6\n l7\n-l8\n+X\n l9\n l10\n l11\n"
        )
        self.assertEqual(unified_diff(before, lines(*after_lines)), expected)

    def test_split_when_gap_exceeds_two_context(self):
        before = lines(*["l%d" % i for i in range(1, 14)])
        after_lines = ["X" if i in (1, 9) else "l%d" % i for i in range(1, 14)]
        expected = (
            "--- a\n+++ b\n"
            "@@ -1,4 +1,4 @@\n-l1\n+X\n l2\n l3\n l4\n"
            "@@ -6,7 +6,7 @@\n l6\n l7\n l8\n-l9\n+X\n l10\n l11\n l12\n"
        )
        self.assertEqual(unified_diff(before, lines(*after_lines)), expected)

    def test_custom_context_thresholds(self):
        before = lines(*["l%d" % i for i in range(1, 8)])
        merged = ["X" if i in (1, 4) else "l%d" % i for i in range(1, 8)]
        self.assertEqual(
            unified_diff(before, lines(*merged), context=1),
            "--- a\n+++ b\n@@ -1,5 +1,5 @@\n-l1\n+X\n l2\n l3\n-l4\n+X\n l5\n",
        )
        separated = ["X" if i in (1, 5) else "l%d" % i for i in range(1, 8)]
        self.assertEqual(
            unified_diff(before, lines(*separated), context=1),
            "--- a\n+++ b\n@@ -1,2 +1,2 @@\n-l1\n+X\n l2\n"
            "@@ -4,3 +4,3 @@\n l4\n-l5\n+X\n l6\n",
        )
        before_long = lines(*["l%d" % i for i in range(1, 13)])
        gap4 = ["X" if i in (3, 8) else "l%d" % i for i in range(1, 13)]
        self.assertEqual(
            unified_diff(before_long, lines(*gap4), context=2),
            "--- a\n+++ b\n@@ -1,10 +1,10 @@\n l1\n l2\n-l3\n+X\n l4\n l5\n l6\n l7\n-l8\n+X\n l9\n l10\n",
        )
        gap5 = ["X" if i in (3, 9) else "l%d" % i for i in range(1, 13)]
        self.assertEqual(
            unified_diff(before_long, lines(*gap5), context=2),
            "--- a\n+++ b\n@@ -1,5 +1,5 @@\n l1\n l2\n-l3\n+X\n l4\n l5\n"
            "@@ -7,5 +7,5 @@\n l7\n l8\n-l9\n+X\n l10\n l11\n",
        )

    def test_context_zero_merges_adjacent_changes_only(self):
        self.assertEqual(
            unified_diff("a\nb\nc\n", "a\nX\nY\n", context=0),
            "--- a\n+++ b\n@@ -2,2 +2,2 @@\n-b\n-c\n+X\n+Y\n",
        )
        self.assertEqual(
            unified_diff("a\nb\nc\n", "a\nX\nc\n", context=0),
            "--- a\n+++ b\n@@ -2 +2 @@\n-b\n+X\n",
        )

    def test_empty_added_or_removed_file_with_context(self):
        before = lines(*["l%d" % i for i in range(1, 15)])
        after_lines = ["X" if i in (3, 12) else "l%d" % i for i in range(1, 15)]
        expected = (
            "--- a\n+++ b\n"
            "@@ -1,5 +1,5 @@\n l1\n l2\n-l3\n+X\n l4\n l5\n"
            "@@ -10,5 +10,5 @@\n l10\n l11\n-l12\n+X\n l13\n l14\n"
        )
        self.assertEqual(unified_diff(before, lines(*after_lines), context=2), expected)


if __name__ == "__main__":
    unittest.main()
