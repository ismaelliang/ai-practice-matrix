import unittest

from mdlite import escape_html, render


class EscapeTests(unittest.TestCase):
    def test_escape_html(self):
        self.assertEqual(escape_html("a & b < c > d"), "a &amp; b &lt; c &gt; d")
        self.assertEqual(escape_html('"q" \'s\''), "&quot;q&quot; &#x27;s&#x27;")
        self.assertEqual(escape_html("plain"), "plain")


class BasicRenderTests(unittest.TestCase):
    def test_paragraphs_and_bold(self):
        self.assertEqual(render("hello"), "<p>hello</p>")
        self.assertEqual(render("hello\nworld"), "<p>hello\nworld</p>")
        self.assertEqual(render("**bold**"), "<p><strong>bold</strong></p>")
        self.assertEqual(render("a\n\nb"), "<p>a</p>\n<p>b</p>")
        self.assertEqual(render(""), "")
        self.assertEqual(render("x < y & z"), "<p>x &lt; y &amp; z</p>")

    def test_rejects_non_string(self):
        with self.assertRaises(ValueError):
            render(123)


if __name__ == "__main__":
    unittest.main()
