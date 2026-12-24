# Five-field cron expressions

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
