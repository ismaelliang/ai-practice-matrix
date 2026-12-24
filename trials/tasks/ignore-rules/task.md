# Gitignore-style ignore rules

The `ignore_rules` package implements a small path-ignore matcher. The seed only
handles simple basename globs and ignores negation, anchoring, directory-only rules,
`**`, escapes and path validation. Complete `IgnoreMatcher` in
`ignore_rules/matcher.py` to the specification below. Do not modify files under
`tests/`.

## Public API

```python
class IgnoreMatcher:
    def __init__(self, lines): ...          # iterable of rule strings
    def is_ignored(self, path, is_dir=False) -> bool
```

`is_ignored` evaluates rules in file order; the **last matching rule wins**: a normal
rule ignores, a negated rule un-ignores. Paths and patterns use `/` separators.

## Rule parsing

- Lines may end with `\r` or `\n`; strip trailing line endings only.
- Strip trailing spaces that are not escaped by an odd number of backslashes. Leading
  spaces are significant.
- If the resulting line is empty, skip it. If its first character is `#`, it is a
  comment; skip it. (`\#` at the start is a literal `#`, not a comment.)
- If its first character is `!`, the rule is negated and the leading `!` is removed.
  (`\!` at the start is a literal `!`.)
- Backslash escapes the next character, making it a literal character in the pattern
  (so `\*`, `\?`, `\[`, `\#`, `\!`, `\ `, `\\` are literals). A trailing lone
  backslash is a literal backslash.
- After negation, if the pattern ends with an unescaped `/`, the rule is
  **directory-only** and the trailing `/` is removed. If what remains is empty, skip
  the rule.
- If the remaining pattern starts with `/`, strip it and mark the rule **anchored**.
- Empty path segments from consecutive slashes are ignored.

## Path validation

`path` must be a non-empty string using `/` separators: no leading or trailing `/`, no
empty segments, no `.` or `..` segments and no backslashes. Anything else (including a
non-string) raises `ValueError`.

## Matching

A rule is checked against the path itself and every ancestor directory prefix of the
path (ancestors are directories; the path itself uses `is_dir`). If any of those
targets matches the rule, the rule matches the path. This makes a matched directory
apply to everything inside it; evaluation is still last-match-wins, so a later negated
rule can re-include a descendant (for example `logs/` followed by `!logs/keep.txt`
keeps `logs/keep.txt`).

How a target matches a rule:

- Directory-only rules match a target only when that target is a directory.
- If the rule is anchored or the pattern contains `/`, match the pattern against the
  full target path (`a/b/c`). Otherwise match it against the basename of that target
  (so `*.log` matches `debug.log` and `logs/debug.log`, and `cache` matches the
  directory `cache` at any depth).
- Matching is segment-based. Split both pattern and target path on `/`:
  - A pattern segment that is exactly `**` matches **zero or more** path segments
    (`a/**/b` matches `a/b`, `a/x/b`, `a/x/y/b`; `**/foo` matches `foo`, `a/foo`;
    `foo/**` matches `foo` and everything under it).
  - Any other pattern segment must match exactly one path segment. Within a segment:
    `*` matches zero or more non-`/` characters, `?` matches exactly one character,
    `[abc]`, `[a-z]` and `[!a-z]` match one character (ranges are inclusive; `!`
    negates the class; an unclosed `[` is a literal `[`), and every other character
    matches itself. Escaped characters are literals. A `**` inside a segment with
    other characters is not special (it behaves like consecutive `*`).

Run existing tests with `make check`.
