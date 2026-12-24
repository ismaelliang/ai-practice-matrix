# Unified diff generator

The `diffkit` package splits text into lines and produces unified diffs. The seed only
handles identical input and naive whole-file replacement. Implement `split_lines` and
`unified_diff` in `diffkit/unified.py` to the exact specification below. Do not modify
files under `tests/`.

## Public API

```python
def split_lines(text) -> list[str]
def unified_diff(before, after, context=3, fromfile="a", tofile="b") -> str
```

`before`, `after`, `fromfile`, `tofile` must be strings and `context` must be an
integer (not bool) >= 0; otherwise raise `ValueError`.

## Line splitting

Lines are separated by `"\n"` only (`"\r"` is ordinary content). A trailing `"\n"` ends
the previous line and does not create an extra empty line:

- `""` -> `[]`
- `"\n"` -> `["\n"]`
- `"a\nb"` -> `["a\n", "b"]`
- `"a\nb\n"` -> `["a\n", "b\n"]`

Each line includes its terminating `"\n"` when present; only the last line may lack it.

## Diff algorithm (deterministic)

Compute the longest common subsequence (LCS) of the two line lists. Walk `i` over
`before` lines and `j` over `after` lines from `(0, 0)`:

- If `before[i] == after[j]`, emit an equal line and advance both.
- Otherwise, if the LCS length of the suffix `before[i+1:]` vs `after[j:]` is greater
  than or equal to the LCS length of `before[i:]` vs `after[j+1:]`, emit a deletion and
  advance `i`; otherwise emit an insertion and advance `j`.
- When one side is exhausted, emit the remaining lines from the other side.

This tie rule (deletion preferred on equal suffix LCS) defines the exact edit script.

## Output format

- If `before == after`, return the empty string `""` (no headers).
- Otherwise start with `--- {fromfile}\n` then `+++ {tofile}\n`.
- Group edits into hunks. Every change (deletion or insertion) gets `context` lines of
  unchanged context before and after it, clamped to the file bounds. Two change runs are
  placed in the same hunk when the number of unchanged lines between them is at most
  `2 * context`, otherwise in separate hunks. With `context == 0`, adjacent changes
  (zero unchanged lines between them) share a hunk and any unchanged line separates
  hunks.
- Hunk header: `@@ -{old_start},{old_count} +{new_start},{new_count} @@\n`, except:
  - omit `,1` when the count is 1 (write `{start}` only);
  - when the count is 0, write `{start},0` where `start` is the number of old (or new)
    lines before the hunk (so inserting into an empty file starts with `-0,0 +1` and a
    deletion of the whole file ends with `+0,0`).
  - counts greater than 1 include `,{count}`. Starts are 1-based line numbers of the
    first line of that side in the hunk.
- Hunk body lines: unchanged `" " + line`, deletion `"-" + line`, insertion `"+" + line`.
  Every emitted diff line ends with `"\n"`. If a source line lacks a trailing `"\n"` and
  appears as a deletion, insertion, or context line (at the end of the file), emit its
  diff line with a trailing `"\n"` and immediately after it the marker line
  `"\ No newline at end of file\n"`. (The marker text is a backslash, a space, and
  `No newline at end of file`.)

Run existing tests with `make check`.
