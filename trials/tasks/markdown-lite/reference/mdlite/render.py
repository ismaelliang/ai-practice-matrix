"""Small Markdown subset renderer."""

import re
import string

_ESCAPABLE = set(string.punctuation)
_DEF_RE = re.compile(r'^ {0,3}\[([^\]]+)\]:[ \t]*(\S+)(?:[ \t]+"([^"]*)")?[ \t]*$')
_FENCE_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*)|)$")
_HR_RE = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_QUOTE_RE = re.compile(r"^ {0,3}> ?(.*)$")
_UL_RE = re.compile(r"^ {0,3}[-*+] (.*)$")
_OL_RE = re.compile(r"^ {0,3}(\d+)\. (.*)$")
_INLINE_DEST_RE = re.compile(r'^([^\s"]+)(?:[ \t]+"([^"]*)")?$')


def escape_html(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )


def _normalize_label(label):
    return " ".join(label.split()).lower()


def _is_alnum(char):
    return ("a" <= char <= "z") or ("A" <= char <= "Z") or ("0" <= char <= "9")


def _is_space(char):
    return char.isspace()


def _resolve_escapes(text):
    out = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] in _ESCAPABLE:
            out.append(text[index + 1])
            index += 2
        else:
            out.append(char)
            index += 1
    return "".join(out)


def _unescaped_positions(text):
    guarded = set()
    index = 0
    while index < len(text):
        if text[index] == "\\" and index + 1 < len(text):
            guarded.add(index + 1)
            index += 2
        else:
            index += 1
    return guarded


def _inline(text, refs):
    out = []
    guarded = _unescaped_positions(text)
    index = 0
    length = len(text)

    def find_bracket(start):
        cursor = start
        while cursor < length:
            if text[cursor] == "]" and cursor not in guarded:
                return cursor
            cursor += 1
        return None

    def find_paren(start):
        cursor = start + 1
        while cursor < length:
            if text[cursor] == ")" and cursor not in guarded:
                return cursor
            cursor += 1
        return None

    while index < length:
        char = text[index]

        if char == "\\":
            if index + 1 < length and text[index + 1] in _ESCAPABLE:
                out.append(escape_html(text[index + 1]))
                index += 2
            else:
                out.append("\\")
                index += 1
            continue

        if char == "`":
            run = 1
            while index + run < length and text[index + run] == "`":
                run += 1
            cursor = index + run
            close = None
            while cursor < length:
                if text[cursor] == "`":
                    other = 1
                    while cursor + other < length and text[cursor + other] == "`":
                        other += 1
                    if other == run:
                        close = cursor
                        break
                    cursor += other
                else:
                    cursor += 1
            if close is not None:
                raw = text[index + run:close].replace("\n", " ")
                if len(raw) >= 2 and raw.startswith(" ") and raw.endswith(" ") and raw.strip(" "):
                    raw = raw[1:-1]
                out.append("<code>" + escape_html(raw) + "</code>")
                index = close + run
            else:
                out.append("`" * run)
                index += run
            continue

        if char == "!" and text.startswith("[", index + 1) and index + 1 not in guarded:
            bracket_start = index + 2
            close = find_bracket(bracket_start)
            if close is None:
                out.append("![")
                index += 2
                continue
            bracket_text = text[bracket_start:close]
            if close + 1 < length and text[close + 1] == "(":
                paren_close = find_paren(close + 1)
                if paren_close is None:
                    out.append("![")
                    index += 2
                    continue
                match = _INLINE_DEST_RE.match(text[close + 2:paren_close].strip())
                if match is None:
                    out.append("![")
                    index += 2
                    continue
                dest = match.group(1)
                title = match.group(2)
                alt = escape_html(_resolve_escapes(bracket_text))
                out.append('<img src="%s"' % escape_html(dest))
                if title is not None:
                    out.append(' title="%s"' % escape_html(title))
                out.append(' alt="%s">' % alt)
                index = paren_close + 1
                continue
            out.append("![")
            index += 2
            continue

        if char == "[":
            bracket_start = index + 1
            close = find_bracket(bracket_start)
            if close is None:
                out.append("[")
                index += 1
                continue
            bracket_text = text[bracket_start:close]
            if close + 1 < length and text[close + 1] == "(":
                paren_close = find_paren(close + 1)
                if paren_close is None:
                    out.append("[")
                    index += 1
                    continue
                match = _INLINE_DEST_RE.match(text[close + 2:paren_close].strip())
                if match is None:
                    out.append("[")
                    index += 1
                    continue
                dest = match.group(1)
                title = match.group(2)
                out.append('<a href="%s"' % escape_html(dest))
                if title is not None:
                    out.append(' title="%s"' % escape_html(title))
                out.append(">" + _inline(bracket_text, refs) + "</a>")
                index = paren_close + 1
                continue
            if close + 1 < length and text[close + 1] == "[" and close + 1 not in guarded:
                label_close = find_bracket(close + 2)
                if label_close is not None:
                    label = _normalize_label(text[close + 2:label_close])
                    if label in refs:
                        dest, title = refs[label]
                        out.append('<a href="%s"' % escape_html(dest))
                        if title is not None:
                            out.append(' title="%s"' % escape_html(title))
                        out.append(">" + _inline(bracket_text, refs) + "</a>")
                        index = label_close + 1
                        continue
                    raw = text[index:label_close + 1]
                    out.append(escape_html(raw))
                    index = label_close + 1
                    continue
            out.append("[")
            index += 1
            continue

        if char in ("*", "_"):
            run = 1
            while index + run < length and text[index + run] == char:
                run += 1
            if run > 3 or index + run >= length or _is_space(text[index + run]):
                out.append(char * run)
                index += run
                continue
            if char == "_" and index > 0 and _is_alnum(text[index - 1]):
                out.append(char * run)
                index += run
                continue
            cursor = index + run
            close = None
            while cursor < length:
                if text[cursor] == char and cursor not in guarded:
                    other = 1
                    while cursor + other < length and text[cursor + other] == char:
                        other += 1
                    if other == run and cursor > index + run and not _is_space(text[cursor - 1]):
                        if char == "_" and cursor + other < length and _is_alnum(text[cursor + other]):
                            cursor += other
                            continue
                        close = cursor
                        break
                    cursor += other
                else:
                    cursor += 1
            if close is None:
                out.append(char * run)
                index += run
                continue
            inner = _inline(text[index + run:close], refs)
            if run == 1:
                out.append("<em>" + inner + "</em>")
            elif run == 2:
                out.append("<strong>" + inner + "</strong>")
            else:
                out.append("<strong><em>" + inner + "</em></strong>")
            index = close + run
            continue

        out.append(escape_html(char))
        index += 1
    return "".join(out)


def _fence_opener(line):
    match = _FENCE_RE.match(line)
    if match is None:
        return None
    fence = match.group(2)
    rest = match.group(3)
    if fence[0] == "`" and "`" in rest:
        return None
    return fence[0], len(fence)


def _starts_block(line):
    return bool(
        _HR_RE.match(line)
        or _HEADING_RE.match(line)
        or _QUOTE_RE.match(line)
        or _UL_RE.match(line)
        or _OL_RE.match(line)
        or _fence_opener(line)
    )


def _collect_definitions(lines):
    refs = {}
    output = []
    for line in lines:
        match = _DEF_RE.match(line)
        if match is None:
            output.append(line)
            continue
        label = _normalize_label(match.group(1))
        if label and label not in refs:
            refs[label] = (match.group(2), match.group(3))
        output.append("")
    return output, refs


def _render_blocks(lines, refs):
    blocks = []
    index = 0
    total = len(lines)
    while index < total:
        line = lines[index]
        if line == "":
            index += 1
            continue
        opener = _fence_opener(line)
        if opener is not None:
            char, size = opener
            closing = re.compile(r"^ {0,3}" + re.escape(char) + "{%d,}$" % size)
            index += 1
            content = []
            while index < total and not closing.match(lines[index]):
                content.append(lines[index])
                index += 1
            if index < total:
                index += 1
            blocks.append("<pre><code>%s</code></pre>" % escape_html("\n".join(content)))
            continue
        heading = _HEADING_RE.match(line)
        if heading is not None:
            level = len(heading.group(1))
            text = heading.group(2) or ""
            text = re.sub(r"[ \t]+#+[ \t]*$", "", text).strip()
            blocks.append("<h%d>%s</h%d>" % (level, _inline(text, refs), level))
            index += 1
            continue
        if _HR_RE.match(line):
            blocks.append("<hr>")
            index += 1
            continue
        if _QUOTE_RE.match(line):
            inner_lines = []
            while index < total:
                match = _QUOTE_RE.match(lines[index])
                if match is None:
                    break
                inner_lines.append(match.group(1))
                index += 1
            inner = _render_blocks(inner_lines, refs)
            if inner:
                blocks.append("<blockquote>\n%s\n</blockquote>" % inner)
            else:
                blocks.append("<blockquote></blockquote>")
            continue
        if _UL_RE.match(line):
            items = []
            while index < total:
                match = _UL_RE.match(lines[index])
                if match is None:
                    break
                items.append("<li>%s</li>" % _inline(match.group(1), refs))
                index += 1
            blocks.append("<ul>\n%s\n</ul>" % "\n".join(items))
            continue
        ordered = _OL_RE.match(line)
        if ordered is not None:
            start = int(ordered.group(1))
            items = []
            while index < total:
                match = _OL_RE.match(lines[index])
                if match is None:
                    break
                items.append("<li>%s</li>" % _inline(match.group(2), refs))
                index += 1
            open_tag = "<ol>" if start == 1 else '<ol start="%d">' % start
            blocks.append("%s\n%s\n</ol>" % (open_tag, "\n".join(items)))
            continue
        paragraph = [line]
        index += 1
        while index < total and lines[index] != "" and not _starts_block(lines[index]):
            paragraph.append(lines[index])
            index += 1
        blocks.append("<p>%s</p>" % _inline("\n".join(paragraph), refs))
    return "\n".join(blocks)


def render(markdown):
    if not isinstance(markdown, str):
        raise ValueError("markdown must be a string")
    normalized = markdown.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip(" ") for line in normalized.split("\n")]
    lines, refs = _collect_definitions(lines)
    return _render_blocks(lines, refs)
