import unittest

from mdlite import escape_html, render


class BasicsTests(unittest.TestCase):
    def test_escape_html_and_validation(self):
        self.assertEqual(escape_html("&<>\"'"), "&amp;&lt;&gt;&quot;&#x27;")
        self.assertEqual(render(""), "")
        self.assertEqual(render("  \n\n  "), "")
        with self.assertRaises(ValueError):
            render(None)
        with self.assertRaises(ValueError):
            render(42)
        self.assertEqual(render("a\r\nb\rc"), "<p>a\nb\nc</p>")
        self.assertEqual(render("a  \nb"), "<p>a\nb</p>")

    def test_headings(self):
        text = (
            "# Title\n\n###### Six\n\n####### Seven\n\n#NoSpace\n\n"
            "## Title ##\n\n## Title#\n\n   ### Indented\n\n    # Four\n\n"
            "# *em* `code`"
        )
        self.assertEqual(
            render(text),
            "<h1>Title</h1>\n<h6>Six</h6>\n<p>####### Seven</p>\n<p>#NoSpace</p>\n"
            "<h2>Title</h2>\n<h2>Title#</h2>\n<h3>Indented</h3>\n"
            "<p>    # Four</p>\n<h1><em>em</em> <code>code</code></h1>",
        )

    def test_horizontal_rules_and_lists(self):
        text = (
            "---\n\n* * *\n\n_ _ _\n\n--\n\n    ---\n\n"
            "- a\n* b\n+ c\n\n3. three\n4. four\n\n1. one\n2. two\n\n"
            "- x\n\nplain\n\n- - -"
        )
        self.assertEqual(
            render(text),
            "<hr>\n<hr>\n<hr>\n<p>--</p>\n<p>    ---</p>\n"
            "<ul>\n<li>a</li>\n<li>b</li>\n<li>c</li>\n</ul>\n"
            '<ol start="3">\n<li>three</li>\n<li>four</li>\n</ol>\n'
            "<ol>\n<li>one</li>\n<li>two</li>\n</ol>\n"
            "<ul>\n<li>x</li>\n</ul>\n<p>plain</p>\n<hr>",
        )


class CodeBlockTests(unittest.TestCase):
    def test_fenced_code_blocks(self):
        text = (
            "```\na < b\n```\n\n~~~python\nprint(1)\n~~~\n\n"
            "````\n```\ninner\n```\n````\n\n```\nunclosed\nline"
        )
        self.assertEqual(
            render(text),
            "<pre><code>a &lt; b</code></pre>\n"
            "<pre><code>print(1)</code></pre>\n"
            "<pre><code>```\ninner\n```</code></pre>\n"
            "<pre><code>unclosed\nline</code></pre>",
        )

    def test_code_content_is_raw_except_html_escape(self):
        self.assertEqual(
            render("```\n**not bold** & <tag>\n```"),
            "<pre><code>**not bold** &amp; &lt;tag&gt;</code></pre>",
        )
        self.assertEqual(render("```\n\n```"), "<pre><code></code></pre>")
        self.assertEqual(render("``` `x`"), "<p>``` <code>x</code></p>")

    def test_code_spans(self):
        text = (
            "`code`\n\n``a ` b``\n\n` a `\n\n`  a  `\n\n`a\nb`\n\n"
            "`**x** <y>`\n\n`open\n\n``a`"
        )
        self.assertEqual(
            render(text),
            "<p><code>code</code></p>\n"
            "<p><code>a ` b</code></p>\n"
            "<p><code>a</code></p>\n"
            "<p><code> a </code></p>\n"
            "<p><code>a b</code></p>\n"
            "<p><code>**x** &lt;y&gt;</code></p>\n"
            "<p>`open</p>\n"
            "<p>``a`</p>",
        )


class BlockquoteTests(unittest.TestCase):
    def test_quotes_nesting_and_lazy_continuation(self):
        text = (
            "> hello\n> world\n\n> # Title\n> \n> - a\n> - b\n\n"
            ">> nested\n\n>\n\n> quote\nplain"
        )
        self.assertEqual(
            render(text),
            "<blockquote>\n<p>hello\nworld</p>\n</blockquote>\n"
            "<blockquote>\n<h1>Title</h1>\n<ul>\n<li>a</li>\n<li>b</li>\n</ul>\n</blockquote>\n"
            "<blockquote>\n<blockquote>\n<p>nested</p>\n</blockquote>\n</blockquote>\n"
            "<blockquote></blockquote>\n"
            "<blockquote>\n<p>quote</p>\n</blockquote>\n<p>plain</p>",
        )


class InlineTests(unittest.TestCase):
    def test_html_escaping_and_backslash_escapes(self):
        self.assertEqual(
            render("hello <world> & \"x\" 'y'"),
            "<p>hello &lt;world&gt; &amp; &quot;x&quot; &#x27;y&#x27;</p>",
        )
        self.assertEqual(
            render("a\\*b\\_c\\`d\\[e\\]\n\n\\q \\\\ end\\"),
            "<p>a*b_c`d[e]</p>\n<p>\\q \\ end\\</p>",
        )

    def test_links_images_and_fallbacks(self):
        text = (
            "[site](https://example.com/a?x=1&y=2)\n\n"
            "[*em*](u \"T & 'q'\")\n\n"
            "![alt *x*](img.png \"t\")\n\n"
            "![plain](pic.png)\n\n"
            "[bad](has space)\n\n"
            "[x](u \"bad\" extra)\n\n"
            "[label]"
        )
        self.assertEqual(
            render(text),
            '<p><a href="https://example.com/a?x=1&amp;y=2">site</a></p>\n'
            '<p><a href="u" title="T &amp; &#x27;q&#x27;"><em>em</em></a></p>\n'
            '<p><img src="img.png" title="t" alt="alt *x*"></p>\n'
            '<p><img src="pic.png" alt="plain"></p>\n'
            "<p>[bad](has space)</p>\n"
            "<p>[x](u &quot;bad&quot; extra)</p>\n"
            "<p>[label]</p>",
        )

    def test_reference_links(self):
        text = (
            "[Home][ref] and [docs][DOCS] and [nope][missing]\n\n"
            "[ref]: https://example.com \"Home\"\n"
            "[docs]: /docs\n"
            "[REF]: https://other"
        )
        self.assertEqual(
            render(text),
            '<p><a href="https://example.com" title="Home">Home</a> and '
            '<a href="/docs">docs</a> and [nope][missing]</p>',
        )
        self.assertEqual(
            render("[x][ Foo   Bar ]\n\n[foo bar]: /path \"T\""),
            '<p><a href="/path" title="T">x</a></p>',
        )

    def test_emphasis_rules(self):
        text = (
            "*em* **strong** ***both*** _em_ __strong__ ___both___\n\n"
            "snake_case_name\n\na_b_ c\n\n_a_b\n\n"
            "**a *b* c**\n\n*a **b** c*\n\n**unclosed\n\na * b*\n\n*a*b\n\n"
            "\\*not em\\*"
        )
        self.assertEqual(
            render(text),
            "<p><em>em</em> <strong>strong</strong> <strong><em>both</em></strong> "
            "<em>em</em> <strong>strong</strong> <strong><em>both</em></strong></p>\n"
            "<p>snake_case_name</p>\n<p>a_b_ c</p>\n<p>_a_b</p>\n"
            "<p><strong>a <em>b</em> c</strong></p>\n"
            "<p><em>a <strong>b</strong> c</em></p>\n"
            "<p>**unclosed</p>\n<p>a * b*</p>\n<p><em>a</em>b</p>\n"
            "<p>*not em*</p>",
        )

    def test_combined_document(self):
        text = (
            "# Report\n\n"
            "Intro with **bold**, *em*, `code`, and [link][r].\n\n"
            "- one\n- two\n\n"
            "> quote **here**\n\n"
            "```js\nconst x = 1 < 2;\n```\n\n"
            "---\n\n"
            "[r]: https://example.com \"Ref\""
        )
        self.assertEqual(
            render(text),
            "<h1>Report</h1>\n"
            "<p>Intro with <strong>bold</strong>, <em>em</em>, <code>code</code>, and "
            '<a href="https://example.com" title="Ref">link</a>.</p>\n'
            "<ul>\n<li>one</li>\n<li>two</li>\n</ul>\n"
            "<blockquote>\n<p>quote <strong>here</strong></p>\n</blockquote>\n"
            "<pre><code>const x = 1 &lt; 2;</code></pre>\n"
            "<hr>",
        )


if __name__ == "__main__":
    unittest.main()
