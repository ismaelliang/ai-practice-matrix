"""Unified diff helper (seed: identical input or whole-file replacement)."""


def split_lines(text):
    if text == "":
        return []
    parts = text.split("\n")
    if text.endswith("\n"):
        return [part + "\n" for part in parts[:-1]]
    return [part + "\n" for part in parts[:-1]] + [parts[-1]]


def unified_diff(before, after, context=3, fromfile="a", tofile="b"):
    if before == after:
        return ""
    old = split_lines(before)
    new = split_lines(after)
    out = ["--- %s\n" % fromfile, "+++ %s\n" % tofile]
    out.append("@@ -1,%d +1,%d @@\n" % (len(old), len(new)))
    out.extend("-" + line for line in old)
    out.extend("+" + line for line in new)
    return "".join(out)
