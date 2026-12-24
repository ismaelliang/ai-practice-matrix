import unittest

from ignore_rules import IgnoreMatcher


class RuleParsingTests(unittest.TestCase):
    def test_comments_escapes_and_trailing_spaces(self):
        matcher = IgnoreMatcher(
            [
                "# comment\n",
                "\n",
                "   \n",
                "*.log  \r\n",
                "\\#notes.txt",
                "\\!important.txt",
                "trailing\\ ",
                "plain\\   ",
            ]
        )
        self.assertFalse(matcher.is_ignored("# comment"))
        self.assertTrue(matcher.is_ignored("debug.log"))
        self.assertTrue(matcher.is_ignored("#notes.txt"))
        self.assertFalse(matcher.is_ignored("notes.txt"))
        self.assertTrue(matcher.is_ignored("!important.txt"))
        self.assertTrue(matcher.is_ignored("trailing "))
        self.assertTrue(matcher.is_ignored("plain "))
        self.assertFalse(matcher.is_ignored("plain"))

    def test_path_validation(self):
        matcher = IgnoreMatcher(["*.log"])
        for bad in (
            "",
            "/abs/path",
            "trailing/",
            "a//b",
            "./a",
            "a/./b",
            "a/../b",
            "a\\b",
            5,
        ):
            with self.subTest(path=bad):
                with self.assertRaises(ValueError):
                    matcher.is_ignored(bad)


class PatternMatchingTests(unittest.TestCase):
    def test_basename_anchored_and_segment_wildcards(self):
        matcher = IgnoreMatcher(
            [
                "*.log",
                "/root.txt",
                "docs/*.md",
                "file?.txt",
                "data[0-9].csv",
                "note[!0-9].txt",
                "\\*.tmp",
            ]
        )
        self.assertTrue(matcher.is_ignored("debug.log"))
        self.assertTrue(matcher.is_ignored("a/b/debug.log"))
        self.assertTrue(matcher.is_ignored("root.txt"))
        self.assertFalse(matcher.is_ignored("a/root.txt"))
        self.assertTrue(matcher.is_ignored("docs/guide.md"))
        self.assertFalse(matcher.is_ignored("docs/sub/guide.md"))
        self.assertFalse(matcher.is_ignored("docsx/guide.md"))
        self.assertTrue(matcher.is_ignored("file1.txt"))
        self.assertFalse(matcher.is_ignored("file12.txt"))
        self.assertTrue(matcher.is_ignored("data5.csv"))
        self.assertFalse(matcher.is_ignored("datax.csv"))
        self.assertTrue(matcher.is_ignored("notea.txt"))
        self.assertFalse(matcher.is_ignored("note5.txt"))
        self.assertTrue(matcher.is_ignored("*.tmp"))
        self.assertFalse(matcher.is_ignored("real.tmp"))

    def test_character_classes_question_mark_and_unclosed_bracket(self):
        matcher = IgnoreMatcher(
            [
                "item[abc].txt",
                "range[a-c].txt",
                "neg[!0-9].txt",
                "q?.txt",
                "bracket[abc.txt",
            ]
        )
        self.assertTrue(matcher.is_ignored("itemb.txt"))
        self.assertFalse(matcher.is_ignored("itemd.txt"))
        self.assertTrue(matcher.is_ignored("rangeb.txt"))
        self.assertFalse(matcher.is_ignored("ranged.txt"))
        self.assertTrue(matcher.is_ignored("negx.txt"))
        self.assertFalse(matcher.is_ignored("neg7.txt"))
        self.assertTrue(matcher.is_ignored("q1.txt"))
        self.assertFalse(matcher.is_ignored("q12.txt"))
        self.assertTrue(matcher.is_ignored("bracket[abc.txt"))
        self.assertFalse(matcher.is_ignored("bracketa.txt"))

    def test_directory_only_inheritance_and_negation(self):
        matcher = IgnoreMatcher(
            ["build/", "logs/", "!logs/keep.txt", "cache", "!cache/important.txt"]
        )
        self.assertTrue(matcher.is_ignored("build", is_dir=True))
        self.assertFalse(matcher.is_ignored("build"))
        self.assertTrue(matcher.is_ignored("build/a.o"))
        self.assertTrue(matcher.is_ignored("build/sub/deep.txt"))
        self.assertFalse(matcher.is_ignored("rebuild", is_dir=True))
        self.assertTrue(matcher.is_ignored("other/build", is_dir=True))
        self.assertTrue(matcher.is_ignored("other/build/file.txt"))
        self.assertTrue(matcher.is_ignored("logs", is_dir=True))
        self.assertTrue(matcher.is_ignored("logs/app.log"))
        self.assertFalse(matcher.is_ignored("logs/keep.txt"))
        self.assertTrue(matcher.is_ignored("logs/sub/keep.txt"))
        self.assertTrue(matcher.is_ignored("cache"))
        self.assertTrue(matcher.is_ignored("cache/data.bin"))
        self.assertFalse(matcher.is_ignored("cache/important.txt"))
        self.assertTrue(matcher.is_ignored("cache/other.txt"))
        self.assertFalse(matcher.is_ignored("cached/file.txt"))

    def test_double_star_segments(self):
        leading = IgnoreMatcher(["**/foo"])
        self.assertTrue(leading.is_ignored("foo"))
        self.assertTrue(leading.is_ignored("x/foo"))
        self.assertTrue(leading.is_ignored("x/y/foo"))
        self.assertTrue(leading.is_ignored("foo/bar"))
        self.assertFalse(leading.is_ignored("foobar"))
        matcher = IgnoreMatcher(["a/**/b", "doc/**/x.md", "foo/**", "a**b"])
        self.assertTrue(matcher.is_ignored("a/b"))
        self.assertTrue(matcher.is_ignored("a/x/b"))
        self.assertTrue(matcher.is_ignored("a/x/y/b"))
        self.assertFalse(matcher.is_ignored("a/xb"))
        self.assertTrue(matcher.is_ignored("doc/x.md"))
        self.assertTrue(matcher.is_ignored("doc/sub/x.md"))
        self.assertTrue(matcher.is_ignored("doc/a/b/x.md"))
        self.assertFalse(matcher.is_ignored("docs/x.md"))
        self.assertTrue(matcher.is_ignored("foo"))
        self.assertTrue(matcher.is_ignored("foo/a/b"))
        self.assertTrue(matcher.is_ignored("axxb"))
        self.assertTrue(matcher.is_ignored("ab"))
        self.assertFalse(matcher.is_ignored("a/xxb"))

    def test_escaped_wildcards_are_literal(self):
        matcher = IgnoreMatcher(["\\*star.txt", "\\?mark.txt", "\\[open.txt"])
        self.assertTrue(matcher.is_ignored("*star.txt"))
        self.assertFalse(matcher.is_ignored("xstar.txt"))
        self.assertTrue(matcher.is_ignored("?mark.txt"))
        self.assertFalse(matcher.is_ignored("amark.txt"))
        self.assertTrue(matcher.is_ignored("[open.txt"))
        self.assertFalse(matcher.is_ignored("o.txt"))

    def test_last_matching_rule_wins(self):
        first = IgnoreMatcher(["*.log", "!keep.log"])
        self.assertTrue(first.is_ignored("a.log"))
        self.assertFalse(first.is_ignored("keep.log"))
        self.assertFalse(first.is_ignored("nested/keep.log"))
        reversed_rules = IgnoreMatcher(["!keep.log", "*.log"])
        self.assertTrue(reversed_rules.is_ignored("keep.log"))
        dir_rules = IgnoreMatcher(["build/", "!build/"])
        self.assertFalse(dir_rules.is_ignored("build", is_dir=True))
        self.assertFalse(dir_rules.is_ignored("build/a.o"))
        anchored_rules = IgnoreMatcher(["/tmp", "!/tmp/keep.txt"])
        self.assertTrue(anchored_rules.is_ignored("tmp/drop.txt"))
        self.assertFalse(anchored_rules.is_ignored("tmp/keep.txt"))
        self.assertFalse(anchored_rules.is_ignored("a/tmp/drop.txt"))

    def test_empty_slashes_and_multiple_rules(self):
        matcher = IgnoreMatcher(
            [
                "docs//*.md",
                "//root-only.txt",
                "node_modules/",
                "important/",
                "!important/keep.txt",
                "",
                "!",
                "/",
            ]
        )
        self.assertTrue(matcher.is_ignored("docs/a.md"))
        self.assertTrue(matcher.is_ignored("root-only.txt"))
        self.assertFalse(matcher.is_ignored("a/root-only.txt"))
        self.assertTrue(matcher.is_ignored("node_modules/pkg/index.js"))
        self.assertFalse(matcher.is_ignored("important/keep.txt"))
        self.assertTrue(matcher.is_ignored("important/drop.txt"))


if __name__ == "__main__":
    unittest.main()
