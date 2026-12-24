# Small Markdown to HTML renderer

The `mdlite` package renders a small explicit Markdown subset to HTML. The seed handles
only paragraphs, simple HTML escaping and `**bold**`. Implement the full specification
below in `mdlite/render.py`; do not modify files under `tests/`.

## Public API

```python
def escape_html(text) -> str
def render(markdown) -> str
```

`render` raises `ValueError` if `markdown` is not a string. `escape_html` replaces
`&` -> `&amp;`, `<` -> `&lt;`, `>` -> `&gt;`, `"` -> `&quot;`, `'` -> `&#x27;`.

## Document preprocessing

- Normalize `\r\n` and `\r` to `\n`. Strip trailing ASCII spaces from every line.
- Reference link definitions: a line matching (with up to 3 leading spaces)
  `[label]: URL` optionally followed by whitespace and `"title"` (URL is a non-empty run
  without whitespace; title contains no `"`) is a definition. Labels are normalized by
  trimming and collapsing internal whitespace to one space and lowercasing. The first
  definition for a label wins; duplicate definitions are ignored. Definition lines are
  removed before block parsing and behave like blank lines. Lines that do not fully
  match the definition shape stay ordinary text.

## Blocks

Blocks are parsed top to bottom and the rendered block strings are joined with `"\n"`.
An empty document (or only blank lines/definitions) renders as `""`.

- **Blank line**: separates blocks (skipped).
- **Fenced code block**: a line with up to 3 leading spaces followed by at least 3
  backticks or 3 tildes opens a fence (a backtick fence line whose trailing text
  contains a backtick is not a fence). The rest of that line is an ignored info string.
  Content runs until a closing line with up to 3 leading spaces, the same fence
  character repeated at least as many times as the opener, and nothing else; without a
  closing line it runs to the end of the document. Output
  `<pre><code>{escape_html(content)}</code></pre>` where content lines are joined with
  `"\n"` (an empty block is `<pre><code></code></pre>`). No inline parsing or stripping
  happens inside code.
- **ATX heading**: up to 3 leading spaces, 1-6 `#`, then a space/tab or end of line,
  followed by heading text. If the text ends with spaces then one or more `#` (preceded
  by whitespace), that closing `#` run and the whitespace before it are removed. Trim
  surrounding whitespace from the heading text. Output `<hN>{inline(text)}</hN>`.
- **Horizontal rule**: up to 3 leading spaces, then at least 3 copies of the same
  character from `-`, `*`, `_`, with optional spaces/tabs between them and nothing
  else. Checked before lists. Output `<hr>`.
- **Blockquote**: one or more consecutive lines with up to 3 leading spaces, `>`, and an
  optional single space; strip that prefix from each line, join with `"\n"` and render
  the result recursively as blocks. Output `<blockquote>\n{inner}\n</blockquote>`, or
  `<blockquote></blockquote>` when the inner rendering is empty.
- **List**: consecutive lines matching up to 3 spaces + (`-`, `*`, or `+`) + one space +
  content (unordered), or up to 3 spaces + digits + `.` + one space + content (ordered).
  Lists are flat (no nesting or continuation lines); a blank line or any non-item line
  ends the list; mixed bullet characters still form one unordered list. Output
  `<ul>\n<li>...</li>\n...</ul>` or `<ol>...</ol>`; an ordered list whose first number
  is not 1 emits `<ol start="N">`. Item content is rendered inline.
- **Paragraph**: consecutive remaining non-blank lines, stopping before a line that
  starts any block above or a reference definition. Join lines with `"\n"` and render
  inline. Output `<p>{inline}</p>`.

## Inline syntax

Scan left to right. Inline text is always HTML-escaped; raw HTML is not supported.

- **Backslash escapes**: `\` followed by an ASCII punctuation character outputs that
  character literally (escaped) and suppresses any inline syntax; `\` before anything
  else (or at end of text) is a literal backslash.
- **Code span**: a run of N >= 1 backticks closes at the next backtick run of exactly N
  backticks (runs of other lengths are content). If there is no closing run, the
  backticks are literal. Replace newlines in the content with single spaces; if the
  content begins and ends with a space and contains non-space content, strip one space
  from each end; output `<code>{escape_html(content)}</code>`. No other inline syntax or
  escapes are processed inside code.
- **Images and links**:
  - `![alt](dest "title")` and `[text](dest "title")` parse until the first unescaped
    `]`, then parenthesised content; within the parentheses, leading/trailing whitespace
    is ignored, and if the content contains whitespace followed by a trailing quoted
    `"title"`, that title is separated (titles contain no `"`). `dest` is a non-empty
    token without whitespace or quotes. If parsing fails, the opening characters are
    literal.
  - Defined links emit `<a href="DEST">TEXT</a>`, or
    `<a href="DEST" title="TITLE">TEXT</a>` when a title is present; `TEXT` is rendered
    inline. Images emit `<img src="DEST" alt="ALT">`, or
    `<img src="DEST" title="TITLE" alt="ALT">` when a title is present; attributes are
    escaped with `escape_html`, and `ALT` is the raw bracket text with backslash escapes
    resolved and HTML-escaped (no inline formatting).
  - `[text][label]` looks up the normalized reference label; when defined it emits the
    same anchor HTML as a link; when undefined the whole construct is literal text.
    Shortcut `[label]` is not a link.
- **Emphasis**: runs of 1, 2 or 3 `*` or `_` are delimiters (`*`/`**`/`***` and
  `_`/`__`/`___`); longer runs are literal. A delimiter run opens emphasis when the next
  character is not whitespace; it closes at the next run of the same character and
  same length whose previous character is not whitespace and whose preceding content is
  non-empty. Underscore opening delimiters additionally must not be immediately
  preceded by an ASCII letter or digit, and underscore closing delimiters must not be
  immediately followed by an ASCII letter or digit (so `snake_case` stays literal).
  Length 1 wraps `<em>`, length 2 `<strong>`, length 3 `<strong><em>`; content is
  rendered inline recursively. Unmatched or invalid delimiters are literal.

Run existing tests with `make check`.
