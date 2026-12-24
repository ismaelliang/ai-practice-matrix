# Interval scheduling on a day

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
