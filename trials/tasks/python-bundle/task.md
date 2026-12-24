# Six-module Python implementation task

This repository contains six small stdlib-only packages: `ratelimit`, `jsonpatch`,
`slots`, `ignore_rules`, `cron_expr` and `diffkit`. Implement every specification below,
editing only the package modules (not files under `tests/`). Run `make check` to run the
existing regression tests.

## Module 1: Rate limiter (`ratelimit`)

The `ratelimit` package in this repository implements a small per-key token-bucket
limiter. Basic integer refill and single-key consumption are already implemented and
covered by `tests/test_limiter.py`. `retry_after` is not implemented, fractional refill
is currently truncated, and several validation and edge-case rules are missing.

Implement the full behaviour in `ratelimit/limiter.py`. Do not modify any file under
`tests/`. Run `make check` (or `python3 tests/run_tests.py` / `python3 -m unittest
discover -s tests -t . -v`) to run the existing tests.

## Public API

```python
class TokenBucketLimiter:
    def __init__(self, capacity, refill_per_second, clock=None): ...
    def allow(self, key, cost=1, now=None) -> bool: ...
    def remaining(self, key, now=None) -> float: ...
    def retry_after(self, key, cost=1, now=None) -> float: ...
```

## Rules

- `capacity` and `refill_per_second` must be finite numbers greater than 0. Reject
  booleans, non-numbers, NaN, infinity and values <= 0 with `ValueError`.
- `clock` defaults to `time.monotonic` and must be callable when provided, otherwise
  raise `ValueError`.
- Each `key` has independent bucket state. A key that is seen for the first time at
  time `now` starts with `capacity` tokens and `last_update = now`.
- `now`, when provided, must be a finite number (booleans rejected); otherwise raise
  `ValueError`. When `now` is `None`, use `clock()`. The value returned by `clock()`
  is used as-is.
- `cost` must be a finite number greater than 0; booleans, non-numbers, NaN, infinity
  and values <= 0 raise `ValueError`. This applies to both `allow` and `retry_after`.
- Refill rule: let `elapsed = now - last_update`.
  - If `elapsed > 0`: `tokens = min(capacity, tokens + elapsed * refill_per_second)`
    and `last_update = now`. Fractional tokens are preserved (do not truncate or
    round).
  - If `elapsed <= 0`: add no tokens and do not move `last_update` backwards; a later
    call with a time after the original `last_update` refills from the original
    `last_update`.
- `allow(key, cost=1, now=None)`:
  - If `cost > capacity`, return `False` without creating or changing any state for
    the key (no refill, no timestamp change, no token consumption).
  - Otherwise refill according to the rule above. If `tokens >= cost`, subtract `cost`
    and return `True`; otherwise leave the (refilled) tokens unchanged and return
    `False`.
- `remaining(key, now=None)` refills according to the rule above and returns the
  current token count without consuming any tokens.
- `retry_after(key, cost=1, now=None)`:
  - If `cost > capacity`, return `float("inf")` without creating or changing state.
  - Otherwise refill; if `tokens >= cost`, return `0.0`; else return
    `(cost - tokens) / refill_per_second` as a float (not rounded). It never consumes
    tokens.
- Times may be equal or go backwards across calls; state must remain deterministic.

## Example

```python
limiter = TokenBucketLimiter(capacity=2, refill_per_second=2)
limiter.allow("user", now=0)       # True, 1 token left
limiter.allow("user", now=0)       # True, 0 tokens left
limiter.retry_after("user", 1, now=0)  # 0.5
```

## Module 2: JSON Patch (`jsonpatch`)

The `jsonpatch` package applies JSON Patch operations to a JSON-compatible Python
document (dicts, lists, strings, numbers, booleans, `None`). The seed implementation only
handles `add`/`replace`/`remove` on dictionaries, and pointer unescaping has an ordering
bug. Extend it to the behaviour below in `jsonpatch/patch.py`. Do not modify files under
`tests/`.

## Public API

```python
class PatchError(ValueError): ...
def apply(document, operations) -> new_document
```

`apply` must never mutate `document` or `operations` (neither on success nor on error).
Operations are applied in order to a working copy; if any operation fails, raise
`PatchError`, leaving the caller's document untouched.

## JSON Pointer

- A path is a string. `""` refers to the whole document. Any non-empty path must start
  with `/`, otherwise raise `PatchError`.
- Split the path on `/` after the first character. In each token, `~1` decodes to `/`
  and `~0` decodes to `~`, decoded left to right in a single pass (`~01` decodes to
  `~1`, not `/`). Any `~` not followed by `0` or `1`, or a non-string path, raises
  `PatchError`.
- Array tokens are `"0"` or a non-negative integer without leading zeroes (digits only),
  except that `"-"` is accepted for `add` to append. Any other array token, negative
  index, or out-of-range index raises `PatchError`. Missing object members or traversing
  through a scalar raise `PatchError`.

## Operations

Every operation is a dict with a string `op` and a string `path`; unknown operations or
malformed operations raise `PatchError`.

- `add`: requires a `value` key (value may be `None`). `path == ""` replaces the whole
  document. On an object, creates or replaces the member (parent must exist). On an
  array, inserts before the index `0..len`; `"-"` appends. The inserted value is a deep
  copy.
- `remove`: requires the target to exist. Removing the root (`path == ""`) raises
  `PatchError`. On an array, removes and shifts elements left.
- `replace`: target must exist (`""` replaces the whole document). This is equivalent to
  remove + add at the same location, except the value is deep-copied.
- `move`: requires a string `from` whose target exists. Cannot move a location into one
  of its own descendants (proper path prefix), otherwise raise `PatchError`. Implemented
  as remove-from then add-to on the resulting document (so moving within an array shifts
  indices); moving a path to itself is a no-op. Moving the root is not supported and
  raises `PatchError`.
- `copy`: requires a string `from` whose target exists; adds a deep copy of that value at
  `path`.
- `test`: requires a `value` key; compares the value at `path` with it using JSON
  equality, raising `PatchError` on mismatch. JSON equality: booleans are equal only to
  booleans; numbers (int/float, not bool) compare numerically (`1 == 1.0`); strings,
  `None`, lists and dicts compare structurally with the same rules. So `{"op": "test",
  "path": "/n", "value": true}` fails when `/n` is `1`.

Existing tests run with `make check`.

## Module 3: Interval scheduling (`slots`)

The `slots` package parses `HH:MM` times and merges busy intervals. `free_slots` and
`book` are not implemented and `merge_intervals` currently only merges strictly
overlapping intervals rather than touching ones. Complete the package in
`slots/schedule.py`. Do not modify files under `tests/`.

Existing `parse_time` / `format_time` behaviour is covered by protected tests: keep
strict zero-padded 24-hour `"HH:MM"` parsing (`00:00`..`23:59`) returning minutes since
midnight, and keep `format_time` returning `"HH:MM"` for ints `0..1439`.

## Public API and rules

An interval is a two-item pair `(start, end)` of integer minutes (`bool` is not an
integer for this API). Every interval must satisfy `start < end`; anything else raises
`ValueError`. Functions never mutate their input sequences.

```python
def merge_intervals(intervals) -> list[tuple[int, int]]
def free_slots(busy, day_start, day_end, min_minutes=1) -> list[tuple[int, int]]
def book(busy, start, end) -> list[tuple[int, int]]
```

- `merge_intervals`: validate every pair, sort by start, and merge overlapping and
  touching intervals (`next_start <= current_end` becomes one interval). Duplicate and
  contained intervals collapse. Empty input returns `[]`. Output is a sorted list of
  tuples.
- `free_slots(busy, day_start, day_end, min_minutes=1)`:
  - `day_start`, `day_end` must be ints (not bools) with `0 <= day_start < day_end <= 1440`;
    `min_minutes` must be a positive int (not bool). Violations raise `ValueError`.
  - Validate every busy interval first (even ones outside the day window).
  - Clip busy intervals to `[day_start, day_end]`, discard empty results, and merge.
  - Return the sorted free gaps inside `[day_start, day_end)`. A gap is included only if
    its length is at least `min_minutes` (exact equality is included; shorter gaps are
    dropped). With no busy intervals the single gap is the whole day if it meets
    `min_minutes`, otherwise `[]`.
- `book(busy, start, end)`:
  - `start` and `end` must be ints (not bools) with `0 <= start < end <= 1440`, else
    raise `ValueError`.
  - Validate busy intervals. If `[start, end)` overlaps any busy interval (half-open:
    `max(start, b_start) < min(end, b_end)`) raise `ValueError`; touching endpoints do
    **not** conflict.
  - Return `merge_intervals(busy + [(start, end)])`; a new booking touching existing
    busy intervals therefore merges with them. The input is never mutated.

Run existing tests with `make check`.

## Module 4: Ignore rules (`ignore_rules`)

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

## Module 5: Cron expressions (`cron_expr`)

The `cron_expr` package parses standard five-field cron expressions and checks
`datetime` values. The seed only accepts `*` and single numbers; lists, ranges, steps,
names, day-field OR semantics and `next_after` are missing or wrong. Complete the
implementation in `cron_expr/expression.py`. Do not modify files under `tests/`.

## Public API

```python
class CronError(ValueError): ...
class CronExpression:
    def __init__(self, expression): ...          # parses and validates; CronError on error
    @classmethod
    def parse(cls, expression) -> "CronExpression": ...
    def matches(self, when) -> bool              # when must be datetime.datetime
    def next_after(self, when) -> datetime.datetime
```

Invalid expressions raise `CronError`. `matches` and `next_after` raise `ValueError` if
`when` is not a `datetime.datetime`.

## Fields

An expression is a string of five whitespace-separated fields (extra surrounding or
repeated whitespace is allowed):

| field | values |
|---|---|
| minute | 0-59 |
| hour | 0-23 |
| day of month | 1-31 |
| month | 1-12 or JAN-DEC (case-insensitive) |
| day of week | 0-7 or SUN-SAT (case-insensitive); 0 and 7 are Sunday, 1 Monday ... 6 Saturday |

Each field is a comma-separated list of non-empty items. Each item is one of:

- `*`: every value in the field range.
- `<value>`: one value (number, or month/day name where allowed).
- `<a>-<b>`: inclusive range; `a` must be <= `b` (descending ranges such as `22-2`
  are invalid). Names are allowed as range endpoints where allowed.
- `<base>/<step>`: values from the base up to the field maximum stepping by `step`.
  `<base>` may be `*`, `<a>-<b>`, or a single `<value>`. `step` must be a positive
  decimal integer. For example `*/15` in minutes is 0,15,30,45; `5/15` is
  5,20,35,50; `MON-FRI/2` is MON,WED,FRI.

Malformed items (empty list items, out-of-range values, unknown names, missing or
zero/negative/non-numeric steps, multiple slashes, reversed ranges, `?`) raise
`CronError`. Day-of-week value 7 means Sunday and matches the same days as 0.

## Matching

`matches(when)` ignores seconds and microseconds and checks minute, hour, month and the
day fields:

- A day field is **unrestricted** only when its raw field text is exactly `*`.
- If day-of-month and day-of-week are both restricted (neither is exactly `*`), the day
  matches when **either** field matches.
- Otherwise the day matches when both fields match (a `*` field matches any day).

Python's `datetime.weekday()` is Monday=0 ... Sunday=6; cron day-of-week is
`(weekday + 1) % 7`: Sunday=0, Monday=1 ... Saturday=6.

`next_after(when)` returns the earliest matching `datetime` strictly after `when`:

- Start from `when` with seconds and microseconds zeroed, plus one minute.
- Returned datetimes have second=0 and microsecond=0 and preserve `when.tzinfo`.
- Search up to 5 years (1830 days) from the starting date inclusive; if no matching
  datetime exists in that window raise `CronError`.

Run existing tests with `make check`.

## Module 6: Unified diff (`diffkit`)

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
