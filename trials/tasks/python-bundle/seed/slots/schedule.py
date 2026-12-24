"""Small interval scheduling helpers for a single day."""

import re

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def parse_time(text):
    """Parse a strict zero-padded HH:MM string into minutes since midnight."""
    if not isinstance(text, str):
        raise ValueError("time must be a string")
    match = _TIME_RE.match(text)
    if match is None:
        raise ValueError("invalid time: %r" % (text,))
    return int(match.group(1)) * 60 + int(match.group(2))


def format_time(minutes):
    """Format minutes since midnight as zero-padded HH:MM."""
    if isinstance(minutes, bool) or not isinstance(minutes, int):
        raise ValueError("minutes must be an integer")
    if minutes < 0 or minutes > 1439:
        raise ValueError("minutes out of range: %r" % (minutes,))
    return "%02d:%02d" % divmod(minutes, 60)


def merge_intervals(intervals):
    """Merge overlapping busy intervals."""
    items = sorted((int(start), int(end)) for start, end in intervals)
    merged = []
    for start, end in items:
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def free_slots(busy, day_start, day_end, min_minutes=1):
    """Return free gaps inside [day_start, day_end)."""
    raise NotImplementedError("free_slots is not implemented yet")


def book(busy, start, end):
    """Book [start, end) and return the merged busy intervals."""
    raise NotImplementedError("book is not implemented yet")
