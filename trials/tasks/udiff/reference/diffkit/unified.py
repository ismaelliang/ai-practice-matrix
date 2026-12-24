"""Deterministic unified diff generator."""

NO_NEWLINE_MARKER = "\\ No newline at end of file\n"


def split_lines(text):
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if text == "":
        return []
    parts = text.split("\n")
    if text.endswith("\n"):
        return [part + "\n" for part in parts[:-1]]
    return [part + "\n" for part in parts[:-1]] + [parts[-1]]


def _validate_args(before, after, context, fromfile, tofile):
    for label, value in (("before", before), ("after", after), ("fromfile", fromfile), ("tofile", tofile)):
        if not isinstance(value, str):
            raise ValueError("%s must be a string" % label)
    if isinstance(context, bool) or not isinstance(context, int) or context < 0:
        raise ValueError("context must be a non-negative integer")


def _diff_ops(old, new):
    n = len(old)
    m = len(new)
    lcs = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        row = lcs[i]
        next_row = lcs[i + 1]
        for j in range(m - 1, -1, -1):
            if old[i] == new[j]:
                row[j] = 1 + next_row[j + 1]
            else:
                below = next_row[j]
                right = row[j + 1]
                row[j] = below if below >= right else right
    ops = []
    i = 0
    j = 0
    while i < n and j < m:
        if old[i] == new[j]:
            ops.append(("equal", i, j))
            i += 1
            j += 1
        elif lcs[i + 1][j] >= lcs[i][j + 1]:
            ops.append(("delete", i, None))
            i += 1
        else:
            ops.append(("insert", None, j))
            j += 1
    while i < n:
        ops.append(("delete", i, None))
        i += 1
    while j < m:
        ops.append(("insert", None, j))
        j += 1
    return ops


def _hunk_ranges(ops, context):
    old_before = [0] * (len(ops) + 1)
    new_before = [0] * (len(ops) + 1)
    for index, op in enumerate(ops):
        old_before[index + 1] = old_before[index] + (1 if op[0] in ("equal", "delete") else 0)
        new_before[index + 1] = new_before[index] + (1 if op[0] in ("equal", "insert") else 0)

    windows = []
    index = 0
    while index < len(ops):
        if ops[index][0] == "equal":
            index += 1
            continue
        start = index
        while index < len(ops) and ops[index][0] != "equal":
            index += 1
        end = index
        window_start = start
        remaining = context
        while window_start > 0 and remaining > 0 and ops[window_start - 1][0] == "equal":
            window_start -= 1
            remaining -= 1
        window_end = end
        remaining = context
        while window_end < len(ops) and remaining > 0 and ops[window_end][0] == "equal":
            window_end += 1
            remaining -= 1
        if windows and window_start <= windows[-1][1]:
            windows[-1] = (windows[-1][0], max(windows[-1][1], window_end))
        else:
            windows.append((window_start, window_end))
    return windows, old_before, new_before


def _format_range(start, count):
    if count == 0:
        return "%d,0" % start
    if count == 1:
        return str(start)
    return "%d,%d" % (start, count)


def unified_diff(before, after, context=3, fromfile="a", tofile="b"):
    _validate_args(before, after, context, fromfile, tofile)
    if before == after:
        return ""
    old = split_lines(before)
    new = split_lines(after)
    ops = _diff_ops(old, new)
    windows, old_before, new_before = _hunk_ranges(ops, context)
    out = ["--- %s\n" % fromfile, "+++ %s\n" % tofile]
    for start, end in windows:
        part = ops[start:end]
        old_count = sum(1 for op in part if op[0] in ("equal", "delete"))
        new_count = sum(1 for op in part if op[0] in ("equal", "insert"))
        old_start = old_before[start] + (1 if old_count > 0 else 0)
        new_start = new_before[start] + (1 if new_count > 0 else 0)
        out.append(
            "@@ -%s +%s @@\n"
            % (_format_range(old_start, old_count), _format_range(new_start, new_count))
        )
        for kind, old_index, new_index in part:
            if kind == "equal":
                line = old[old_index]
                prefix = " "
            elif kind == "delete":
                line = old[old_index]
                prefix = "-"
            else:
                line = new[new_index]
                prefix = "+"
            if line.endswith("\n"):
                out.append(prefix + line)
            else:
                out.append(prefix + line + "\n")
                out.append(NO_NEWLINE_MARKER)
    return "".join(out)
