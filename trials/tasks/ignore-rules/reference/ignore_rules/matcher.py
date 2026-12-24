"""Gitignore-style path matcher over a small explicit rule subset."""

_LIT = "lit"
_STAR = "star"
_QMARK = "qmark"
_CLASS = "class"


def _strip_line_ending(line):
    text = line
    while text.endswith("\n") or text.endswith("\r"):
        text = text[:-1]
    return text


def _strip_unescaped_trailing_spaces(text):
    end = len(text)
    while end > 0 and text[end - 1] == " ":
        backslashes = 0
        index = end - 2
        while index >= 0 and text[index] == "\\":
            backslashes += 1
            index -= 1
        if backslashes % 2 == 1:
            break
        end -= 1
    return text[:end]


def _ends_with_unescaped_slash(text):
    if not text.endswith("/"):
        return False
    backslashes = 0
    index = len(text) - 2
    while index >= 0 and text[index] == "\\":
        backslashes += 1
        index -= 1
    return backslashes % 2 == 0


def _parse_class(pattern, start):
    """Parse a character class starting at pattern[start] == '['.

    Returns (atom, next_index) or (None, start + 1) when unclosed/empty.
    """
    index = start + 1
    negated = False
    if index < len(pattern) and pattern[index] == "!":
        negated = True
        index += 1
    items = []
    while index < len(pattern) and pattern[index] != "]":
        char = pattern[index]
        if char == "\\" and index + 1 < len(pattern):
            char = pattern[index + 1]
            index += 2
        else:
            index += 1
        if (
            index + 1 < len(pattern)
            and pattern[index] == "-"
            and pattern[index + 1] != "]"
        ):
            index += 1
            upper = pattern[index]
            if upper == "\\" and index + 1 < len(pattern):
                upper = pattern[index + 1]
                index += 2
            else:
                index += 1
            if ord(char) <= ord(upper):
                items.append(("range", char, upper))
            else:
                items.append(("range", upper, char))
        else:
            items.append(("char", char))
    if index >= len(pattern) or pattern[index] != "]":
        return None, start + 1
    if not items:
        # "[]" or "[!]" is treated as a literal '['.
        return None, start + 1
    return (_CLASS, negated, tuple(items)), index + 1


def _parse_segments(pattern):
    segments = []
    current = []
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if char == "\\":
            if index + 1 < len(pattern):
                current.append((_LIT, pattern[index + 1]))
                index += 2
            else:
                current.append((_LIT, "\\"))
                index += 1
            continue
        if char == "/":
            if current:
                segments.append(_finish_segment(current))
                current = []
            index += 1
            continue
        if char == "*":
            current.append((_STAR,))
            index += 1
            continue
        if char == "?":
            current.append((_QMARK,))
            index += 1
            continue
        if char == "[":
            atom, next_index = _parse_class(pattern, index)
            if atom is not None:
                current.append(atom)
                index = next_index
                continue
            current.append((_LIT, "["))
            index += 1
            continue
        current.append((_LIT, char))
        index += 1
    if current:
        segments.append(_finish_segment(current))
    return segments


def _finish_segment(atoms):
    if len(atoms) == 2 and atoms[0][0] == _STAR and atoms[1][0] == _STAR:
        return ("globstar",)
    collapsed = []
    for atom in atoms:
        if atom[0] == _STAR and collapsed and collapsed[-1][0] == _STAR:
            continue
        collapsed.append(atom)
    return ("segment", tuple(collapsed))


def _class_matches(atom, char):
    negated = atom[1]
    matched = False
    for item in atom[2]:
        if item[0] == "char":
            if char == item[1]:
                matched = True
                break
        else:
            if ord(item[1]) <= ord(char) <= ord(item[2]):
                matched = True
                break
    return (not matched) if negated else matched


def _match_atoms(atoms, text):
    memo = {}

    def walk(ai, ti):
        key = (ai, ti)
        if key in memo:
            return memo[key]
        if ai == len(atoms):
            result = ti == len(text)
        else:
            atom = atoms[ai]
            kind = atom[0]
            if kind == _LIT:
                result = ti < len(text) and text[ti] == atom[1] and walk(ai + 1, ti + 1)
            elif kind == _QMARK:
                result = ti < len(text) and walk(ai + 1, ti + 1)
            elif kind == _STAR:
                result = walk(ai + 1, ti) or (ti < len(text) and walk(ai, ti + 1))
            else:
                result = (
                    ti < len(text)
                    and _class_matches(atom, text[ti])
                    and walk(ai + 1, ti + 1)
                )
        memo[key] = result
        return result

    return walk(0, 0)


def _match_segments(pattern_segments, path_segments):
    memo = {}

    def walk(pi, si):
        key = (pi, si)
        if key in memo:
            return memo[key]
        if pi == len(pattern_segments):
            result = si == len(path_segments)
        else:
            kind, *rest = pattern_segments[pi]
            if kind == "globstar":
                result = walk(pi + 1, si) or (
                    si < len(path_segments) and walk(pi, si + 1)
                )
            else:
                result = (
                    si < len(path_segments)
                    and _match_atoms(rest[0], path_segments[si])
                    and walk(pi + 1, si + 1)
                )
        memo[key] = result
        return result

    return walk(0, 0)


def _validate_path(path):
    if not isinstance(path, str):
        raise ValueError("path must be a string")
    if not path:
        raise ValueError("path must not be empty")
    if "\\" in path:
        raise ValueError("path must use '/' separators")
    if path.startswith("/") or path.endswith("/"):
        raise ValueError("path must be relative without leading/trailing slash")
    parts = path.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            raise ValueError("invalid path segment: %r" % (part,))
    return parts


def _parse_rule(raw_line):
    if not isinstance(raw_line, str):
        raise ValueError("rule lines must be strings")
    text = _strip_line_ending(raw_line)
    text = _strip_unescaped_trailing_spaces(text)
    if not text:
        return None
    if text[0] == "#":
        return None
    negated = False
    if text[0] == "!":
        negated = True
        text = text[1:]
    dir_only = False
    while _ends_with_unescaped_slash(text):
        dir_only = True
        text = text[:-1]
    if not text:
        return None
    anchored = False
    if text.startswith("/"):
        anchored = True
        text = text[1:]
    segments = _parse_segments(text)
    if not segments:
        return None
    has_slash = "/" in text
    return {
        "negated": negated,
        "dir_only": dir_only,
        "anchored": anchored,
        "has_slash": has_slash,
        "segments": segments,
    }


def _rule_matches_target(rule, target_parts, target_is_dir):
    if rule["dir_only"] and not target_is_dir:
        return False
    if rule["anchored"] or rule["has_slash"]:
        return _match_segments(rule["segments"], target_parts)
    return _match_segments(rule["segments"], [target_parts[-1]])


def _rule_matches_path(rule, path_parts, is_dir):
    for length in range(1, len(path_parts)):
        target_parts = path_parts[:length]
        if _rule_matches_target(rule, target_parts, True):
            return True
    return _rule_matches_target(rule, path_parts, is_dir)


class IgnoreMatcher:
    def __init__(self, lines):
        self.rules = []
        for line in lines:
            rule = _parse_rule(line)
            if rule is not None:
                self.rules.append(rule)

    def is_ignored(self, path, is_dir=False):
        path_parts = _validate_path(path)
        ignored = False
        for rule in self.rules:
            if _rule_matches_path(rule, path_parts, is_dir):
                ignored = not rule["negated"]
        return ignored
