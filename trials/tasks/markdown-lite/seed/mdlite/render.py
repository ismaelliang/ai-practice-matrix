"""Small Markdown renderer (seed: paragraphs and **bold** only)."""


def escape_html(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )


def _inline(text):
    return escape_html(text).replace("**", "\x00")  # placeholder unused


def render(markdown):
    if not isinstance(markdown, str):
        raise ValueError("markdown must be a string")
    text = markdown.replace("\r\n", "\n").replace("\r", "\n")
    blocks = []
    for chunk in text.split("\n\n"):
        if not chunk.strip():
            continue
        html = escape_html(chunk)
        parts = html.split("**")
        if len(parts) > 1 and len(parts) % 2 == 1:
            out = [parts[0]]
            for index in range(1, len(parts), 2):
                out.append("<strong>" + parts[index] + "</strong>")
                if index + 1 < len(parts):
                    out.append(parts[index + 1])
            html = "".join(out)
        blocks.append("<p>" + html + "</p>")
    return "\n".join(blocks)
